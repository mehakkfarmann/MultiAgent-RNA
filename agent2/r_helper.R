#!/usr/bin/env Rscript

# Fixed R helper for Agent 2 V13 Step 1a and Step 2.
# Usage: Rscript --vanilla r_helper.R <request-file> <response-file>
#
# Security boundary:
# - Formula text is parsed in R and its AST is restricted BEFORE any evaluation.
# - This helper never calls eval(), source() or system().
# - Step 2 passes only the validated formula to model.matrix() on a data frame
#   built from decoded columns, then runs qr(X, LAPACK = FALSE, tol = 1e-7).
# - Request and response fields are hex-encoded so data cannot become R code.

hex_decode <- function(x) {
  if (length(x) != 1L || is.na(x) || !nzchar(x)) {
    return("")
  }
  if (grepl("[^0-9A-Fa-f]", x)) {
    stop("invalid hexadecimal field")
  }
  if (nchar(x) %% 2L != 0L) {
    stop("odd-length hexadecimal field")
  }
  starts <- seq.int(1L, nchar(x), by = 2L)
  bytes <- strtoi(substring(x, starts, starts + 1L), base = 16L)
  if (anyNA(bytes)) {
    stop("invalid hexadecimal byte")
  }
  out <- rawToChar(as.raw(bytes))
  Encoding(out) <- "UTF-8"
  out
}

hex_encode <- function(x) {
  if (length(x) != 1L || is.na(x)) {
    return("")
  }
  bytes <- charToRaw(enc2utf8(as.character(x)))
  if (!length(bytes)) {
    return("")
  }
  paste(sprintf("%02x", as.integer(bytes)), collapse = "")
}

write_response <- function(path, fields) {
  lines <- vapply(
    names(fields),
    function(name) {
      value <- fields[[name]]
      if (is.null(value) || length(value) == 0L || is.na(value[[1L]])) {
        value <- ""
      }
      paste0(name, "=", as.character(value[[1L]]))
    },
    character(1L)
  )
  payload <- paste0(paste(lines, collapse = "\n"), "\n")
  con <- file(path, open = "wb")
  on.exit(close(con), add = TRUE)
  writeBin(charToRaw(enc2utf8(payload)), con)
}

read_request <- function(path) {
  lines <- readLines(path, warn = FALSE, encoding = "UTF-8")
  lines <- lines[nzchar(lines)]
  keys <- sub("=.*$", "", lines)
  vals <- sub("^[^=]*=", "", lines)
  if (anyDuplicated(keys)) {
    stop("duplicate request keys")
  }
  setNames(as.list(vals), keys)
}

deseq2_info <- function() {
  # The discovery probe must verify that the DESeq2 namespace actually loads.
  # find.package() only checks that a package directory exists, so an
  # unloadable package would be misreported as available. requireNamespace()
  # costs ~13-19 s per R process on the reference machine; the Python bridge
  # uses a justified 60 s timeout for the probe.
  available <- tryCatch(
    suppressWarnings(
      suppressMessages(requireNamespace("DESeq2", quietly = TRUE))
    ),
    error = function(e) FALSE
  )
  available <- isTRUE(available)
  version <- ""
  if (available) {
    version <- tryCatch(
      as.character(packageVersion("DESeq2")),
      error = function(e) ""
    )
    if (!length(version) || is.na(version[[1L]])) {
      version <- ""
    } else {
      version <- version[[1L]]
    }
  }
  list(available = available, version = version)
}

reject_formula <- function(code, message) {
  cond <- structure(
    class = c("formula_rejection", "error", "condition"),
    list(message = message, call = NULL, code = code)
  )
  stop(cond)
}

validate_formula_ast <- function(formula_text, allowed_columns) {
  used <- character(0)
  interaction_symbols <- character(0)

  add_symbol <- function(name, in_interaction = FALSE) {
    if (identical(name, ".")) {
      reject_formula(
        "FORMULA_UNSAFE",
        "'.' is not allowed in design formulas"
      )
    }
    if (!(name %in% allowed_columns)) {
      reject_formula(
        "FORMULA_UNKNOWN_COLUMN",
        sprintf(
          "Formula symbol '%s' does not match a metadata column",
          name
        )
      )
    }
    if (!(name %in% used)) {
      used <<- c(used, name)
    }
    if (isTRUE(in_interaction) && !(name %in% interaction_symbols)) {
      interaction_symbols <<- c(interaction_symbols, name)
    }
  }

  walk_node <- function(node, in_interaction = FALSE) {
    if (is.null(node)) {
      reject_formula("FORMULA_UNSAFE", "NULL is not allowed in design formulas")
    }
    if (is.symbol(node)) {
      add_symbol(as.character(node), in_interaction)
      return(invisible(NULL))
    }
    if (is.call(node)) {
      head <- node[[1L]]
      if (!is.symbol(head)) {
        reject_formula(
          "FORMULA_UNSAFE",
          "Computed function calls are not allowed"
        )
      }
      op <- as.character(head)
      if (identical(op, "~")) {
        reject_formula("FORMULA_UNSAFE", "Nested '~' is not allowed")
      }
      if (op %in% c("+", "*", ":")) {
        if (length(node) != 3L) {
          reject_formula(
            "FORMULA_UNSAFE",
            sprintf("Operator '%s' must be binary", op)
          )
        }
        child_in_interaction <- isTRUE(in_interaction) || op %in% c("*", ":")
        walk_node(node[[2L]], child_in_interaction)
        walk_node(node[[3L]], child_in_interaction)
        return(invisible(NULL))
      }
      if (identical(op, "-")) {
        if (length(node) != 2L) {
          reject_formula(
            "FORMULA_UNSAFE",
            "Binary '-' is not allowed; only unary -1 is accepted"
          )
        }
        arg <- node[[2L]]
        if (
          !is.numeric(arg) ||
            length(arg) != 1L ||
            is.na(arg) ||
            !is.finite(arg) ||
            !(as.numeric(arg) == 1)
        ) {
          reject_formula(
            "FORMULA_UNSAFE",
            "Unary '-' is only allowed for -1"
          )
        }
        return(invisible(NULL))
      }
      reject_formula(
        "FORMULA_UNSAFE",
        sprintf(
          paste0(
            "Unsupported call or function '%s'; function calls and ",
            "grouping are rejected before evaluation"
          ),
          op
        )
      )
    }
    if (is.atomic(node)) {
      if (is.numeric(node) && !is.object(node)) {
        if (
          length(node) != 1L ||
            is.na(node) ||
            !is.finite(node) ||
            !(node == 0 || node == 1)
        ) {
          reject_formula(
            "FORMULA_UNSAFE",
            "Numeric constants other than 0 or 1 are not allowed"
          )
        }
        return(invisible(NULL))
      }
      reject_formula(
        "FORMULA_UNSAFE",
        sprintf(
          "Disallowed constant type: %s",
          paste(class(node), collapse = "/")
        )
      )
    }
    reject_formula(
      "FORMULA_UNSAFE",
      sprintf(
        "Disallowed expression type: %s",
        paste(class(node), collapse = "/")
      )
    )
  }

  tryCatch(
    {
      parsed <- tryCatch(
        parse(text = formula_text, keep.source = FALSE),
        error = function(e) {
          reject_formula(
            "FORMULA_UNSAFE",
            paste0("Formula parse error: ", conditionMessage(e))
          )
        }
      )
      if (length(parsed) == 0L) {
        reject_formula("FORMULA_UNSAFE", "Formula is empty")
      }
      if (length(parsed) != 1L) {
        reject_formula(
          "FORMULA_UNSAFE",
          sprintf(
            paste0(
              "Formula must be exactly one expression; found %d ",
              "expressions (semicolons/multiple expressions are rejected)"
            ),
            length(parsed)
          )
        )
      }
      expression <- parsed[[1L]]
      if (
        !is.call(expression) ||
          !is.symbol(expression[[1L]]) ||
          !identical(as.character(expression[[1L]]), "~")
      ) {
        reject_formula(
          "FORMULA_UNSAFE",
          "Formula must start with '~'"
        )
      }
      if (length(expression) != 2L) {
        reject_formula(
          "FORMULA_UNSAFE",
          paste0(
            "Response/LHS formulas are rejected; supply a right-hand-side-only ",
            "formula starting with '~'"
          )
        )
      }
      walk_node(expression[[2L]])
      list(
        status = "ok",
        symbols = used,
        interaction_symbols = interaction_symbols,
        message = ""
      )
    },
    formula_rejection = function(e) {
      list(
        status = "rejected",
        error_code = e$code,
        symbols = used,
        interaction_symbols = interaction_symbols,
        message = conditionMessage(e)
      )
    },
    error = function(e) {
      list(
        status = "error",
        error_code = "HELPER_INTERNAL_ERROR",
        symbols = used,
        interaction_symbols = interaction_symbols,
        message = conditionMessage(e)
      )
    }
  )
}

format_items <- function(prefix, items) {
  shown <- utils::head(items, 5L)
  suffix <- ""
  if (length(items) > 5L) {
    suffix <- sprintf("; ... and %d more", length(items) - 5L)
  }
  paste0(prefix, ": ", paste(shown, collapse = "; "), suffix)
}

validate_formula_request <- function(req) {
  formula_text <- hex_decode(req$formula_hex)
  n_cols <- suppressWarnings(as.integer(req$n_columns))
  n_rows <- suppressWarnings(as.integer(req$n_rows))
  if (is.na(n_cols) || n_cols < 0L || is.na(n_rows) || n_rows < 0L) {
    stop("invalid request dimensions")
  }
  n_placeholders <- suppressWarnings(as.integer(req$n_placeholders))
  if (is.na(n_placeholders) || n_placeholders < 0L) {
    stop("invalid placeholder count")
  }
  placeholders <- character(n_placeholders)
  if (n_placeholders > 0L) {
    for (i in seq_len(n_placeholders)) {
      placeholders[[i]] <- hex_decode(
        req[[paste0("placeholder_", i - 1L, "_hex")]]
      )
    }
  }
  placeholders <- tolower(placeholders)

  column_names <- character(n_cols)
  columns <- vector("list", n_cols)
  for (i in seq_len(n_cols)) {
    idx <- i - 1L
    name_key <- paste0("column_", idx, "_name_hex")
    if (is.null(req[[name_key]])) {
      stop(paste0("missing request key: ", name_key))
    }
    column_names[[i]] <- hex_decode(req[[name_key]])
    values <- character(n_rows)
    for (r in seq_len(n_rows)) {
      value_key <- paste0("column_", idx, "_row_", r - 1L, "_hex")
      if (is.null(req[[value_key]])) {
        stop(paste0("missing request key: ", value_key))
      }
      values[[r]] <- hex_decode(req[[value_key]])
    }
    columns[[i]] <- values
  }
  names(columns) <- column_names

  result <- validate_formula_ast(formula_text, column_names)
  if (!identical(result$status, "ok")) {
    return(result)
  }
  if (n_rows == 0L) {
    return(list(
      status = "rejected",
      error_code = "FORMULA_MISSING_VALUE",
      symbols = result$symbols,
      interaction_symbols = result$interaction_symbols,
      message = "Metadata table has no rows; formula values cannot be validated"
    ))
  }

  missing_items <- character(0)
  nonfinite_items <- character(0)
  sample_ids <- if ("sample_id" %in% column_names) {
    columns[["sample_id"]]
  } else {
    as.character(seq_len(n_rows))
  }
  for (name in result$symbols) {
    values <- columns[[name]]
    if (n_rows == 0L) {
      next
    }
    for (r in seq_len(n_rows)) {
      raw_value <- values[[r]]
      trimmed <- trimws(raw_value)
      lower <- tolower(trimmed)
      label <- sprintf(
        "column '%s' row %d (sample_id '%s') value '%s'",
        name,
        r,
        sample_ids[[r]],
        raw_value
      )
      if (!nzchar(trimmed) || lower %in% placeholders) {
        missing_items <- c(missing_items, label)
      } else if (
        lower %in% c("inf", "+inf", "-inf", "infinity", "-infinity")
      ) {
        nonfinite_items <- c(nonfinite_items, label)
      }
    }
  }
  if (length(missing_items) > 0L) {
    return(list(
      status = "rejected",
      error_code = "FORMULA_MISSING_VALUE",
      symbols = result$symbols,
      interaction_symbols = result$interaction_symbols,
      message = format_items(
        "Missing or placeholder values in formula columns",
        missing_items
      )
    ))
  }
  if (length(nonfinite_items) > 0L) {
    return(list(
      status = "rejected",
      error_code = "FORMULA_NONFINITE_VALUE",
      symbols = result$symbols,
      interaction_symbols = result$interaction_symbols,
      message = format_items(
        "Non-finite values in formula columns",
        nonfinite_items
      )
    ))
  }
  list(
    status = "ok",
    symbols = result$symbols,
    interaction_symbols = result$interaction_symbols,
    message = ""
  )
}

encode_symbols <- function(symbols) {
  if (!length(symbols)) {
    return("")
  }
  paste(vapply(symbols, hex_encode, character(1L)), collapse = ",")
}

encode_named_strings <- function(pairs) {
  if (!length(pairs)) {
    return("")
  }
  parts <- vapply(
    names(pairs),
    function(name) {
      paste0(hex_encode(name), ":", hex_encode(pairs[[name]]))
    },
    character(1L)
  )
  paste(parts, collapse = ";")
}

encode_named_lists <- function(entries) {
  if (!length(entries)) {
    return("")
  }
  parts <- vapply(
    names(entries),
    function(name) {
      values <- entries[[name]]
      encoded_values <- if (length(values)) {
        paste(vapply(values, hex_encode, character(1L)), collapse = ",")
      } else {
        ""
      }
      paste0(hex_encode(name), "=", encoded_values)
    },
    character(1L)
  )
  paste(parts, collapse = ";")
}

parse_design_request <- function(req) {
  formula_text <- hex_decode(req$formula_hex)
  n_cols <- suppressWarnings(as.integer(req$n_columns))
  n_rows <- suppressWarnings(as.integer(req$n_rows))
  if (is.na(n_cols) || n_cols < 0L || is.na(n_rows) || n_rows < 0L) {
    stop("invalid request dimensions")
  }
  column_names <- character(n_cols)
  columns <- vector("list", n_cols)
  for (i in seq_len(n_cols)) {
    idx <- i - 1L
    name_key <- paste0("column_", idx, "_name_hex")
    if (is.null(req[[name_key]])) {
      stop(paste0("missing request key: ", name_key))
    }
    column_names[[i]] <- hex_decode(req[[name_key]])
    values <- character(n_rows)
    for (r in seq_len(n_rows)) {
      value_key <- paste0("column_", idx, "_row_", r - 1L, "_hex")
      if (is.null(req[[value_key]])) {
        stop(paste0("missing request key: ", value_key))
      }
      values[[r]] <- hex_decode(req[[value_key]])
    }
    columns[[i]] <- values
  }
  names(columns) <- column_names

  n_types <- suppressWarnings(as.integer(req$n_types))
  if (is.na(n_types) || n_types < 0L) {
    stop("invalid column type count")
  }
  column_types <- list()
  if (n_types > 0L) {
    for (i in seq_len(n_types)) {
      idx <- i - 1L
      name_key <- paste0("type_", idx, "_name_hex")
      value_key <- paste0("type_", idx, "_value_hex")
      if (is.null(req[[name_key]]) || is.null(req[[value_key]])) {
        stop(paste0("missing request key: ", name_key))
      }
      name <- hex_decode(req[[name_key]])
      value <- hex_decode(req[[value_key]])
      if (!(name %in% column_names)) {
        reject_formula(
          "COLUMN_TYPE_UNKNOWN_COLUMN",
          sprintf(
            "column_types declares unknown column '%s'; it does not match any metadata column",
            name
          )
        )
      }
      if (!(value %in% c("factor", "numeric"))) {
        reject_formula(
          "DESIGN_MATRIX_FAILED",
          sprintf(
            "column_types value for '%s' must be 'factor' or 'numeric'",
            name
          )
        )
      }
      column_types[[name]] <- value
    }
  }

  n_samples <- suppressWarnings(as.integer(req$n_samples))
  if (is.na(n_samples) || n_samples < 0L) {
    stop("invalid sample count")
  }
  sample_ids <- character(n_samples)
  if (n_samples > 0L) {
    for (i in seq_len(n_samples)) {
      key <- paste0("sample_", i - 1L, "_hex")
      if (is.null(req[[key]])) {
        stop(paste0("missing request key: ", key))
      }
      sample_ids[[i]] <- hex_decode(req[[key]])
    }
  }

  contrast_present <- identical(req$contrast_present, "true")
  contrast <- list(present = FALSE, column = "", numerator = "", denominator = "")
  if (contrast_present) {
    for (key in c(
      "contrast_column_hex",
      "contrast_numerator_hex",
      "contrast_denominator_hex"
    )) {
      if (is.null(req[[key]])) {
        stop(paste0("missing request key: ", key))
      }
    }
    contrast <- list(
      present = TRUE,
      column = hex_decode(req$contrast_column_hex),
      numerator = hex_decode(req$contrast_numerator_hex),
      denominator = hex_decode(req$contrast_denominator_hex)
    )
  }

  # V13 Step 4b: optional reduced formula. The key is present only when the
  # caller declared a reduced formula that passed the Step 4a AST restriction;
  # it is never guessed, filled in or defaulted here.
  reduced_formula_text <- ""
  if (!is.null(req$reduced_formula_hex)) {
    reduced_formula_text <- hex_decode(req$reduced_formula_hex)
  }

  list(
    formula_text = formula_text,
    n_cols = n_cols,
    n_rows = n_rows,
    column_names = column_names,
    columns = columns,
    column_types = column_types,
    sample_ids = sample_ids,
    contrast = contrast,
    reduced_formula_text = reduced_formula_text
  )
}

build_design_matrix_core <- function(req, symbols, interaction_symbols = character(0)) {
  parsed_request <- parse_design_request(req)
  columns <- parsed_request$columns
  column_types <- parsed_request$column_types
  sample_ids <- parsed_request$sample_ids
  n_rows <- parsed_request$n_rows

  # V13 Step 4b: reduced design matrix state. "not_requested" when no reduced
  # formula was sent. The reduced computation never changes the full-matrix
  # response: any reduced-side failure keeps status "ok" and is reported via
  # reduced_status/reduced_error_code/reduced_message instead of rejecting or
  # erroring the whole request.
  reduced_formula_text <- parsed_request$reduced_formula_text
  reduced_requested <- nzchar(reduced_formula_text)
  reduced_status <- "not_requested"
  reduced_error_code <- ""
  reduced_message <- ""
  reduced_symbols <- character(0)
  reduced_p <- NULL
  reduced_rank <- NULL
  nested <- ""
  rank_difference <- NULL
  reduced_coefficients <- character(0)

  # V13 Step 3b: contrast estimability state. "not_requested" when no
  # contrast was accepted for estimability assessment. Any estimability
  # failure keeps status "ok" and is reported via
  # estimability_status/estimability_error_code/estimability_message; the
  # full-matrix response is never changed.
  estimability_status <- "not_requested"
  estimability_error_code <- ""
  estimability_message <- ""
  estimable <- NULL
  contrast_rank <- NULL
  estimability_coefficient <- ""

  if (reduced_requested) {
    # The reduced formula goes through the same safe AST restriction and the
    # same missing/placeholder/non-finite value checks as the full formula,
    # by re-running validate_formula_request on a copy of the request whose
    # formula field is the reduced formula. A failure here is a reduced-side
    # failure only; the full request is never rejected because of it.
    reduced_req <- req
    reduced_req$formula_hex <- hex_encode(reduced_formula_text)
    reduced_validation <- tryCatch(
      validate_formula_request(reduced_req),
      error = function(e) {
        list(
          status = "rejected",
          error_code = "REDUCED_DESIGN_FAILED",
          symbols = character(0),
          message = conditionMessage(e)
        )
      }
    )
    if (identical(reduced_validation$status, "ok")) {
      reduced_symbols <- reduced_validation$symbols
    } else {
      reduced_status <- "failed"
      reduced_code <- reduced_validation$error_code
      if (is.null(reduced_code) || !nzchar(reduced_code)) {
        reduced_code <- "FORMULA_UNSAFE"
      }
      reduced_error_code <- reduced_code
      reduced_message <- reduced_validation$message
    }
  }

  if (!("sample_id" %in% parsed_request$column_names)) {
    reject_formula(
      "DESIGN_SAMPLE_MISMATCH",
      paste0(
        "Metadata table has no sample_id column, so modeling rows cannot be ",
        "matched to count-matrix columns; rows are not dropped automatically"
      )
    )
  }
  metadata_ids <- columns[["sample_id"]]
  duplicate_metadata <- unique(metadata_ids[duplicated(metadata_ids)])
  if (length(duplicate_metadata) > 0L) {
    reject_formula(
      "DESIGN_SAMPLE_MISMATCH",
      format_items(
        sprintf(
          "Metadata has %d duplicate sample_id value(s); rows are not dropped automatically",
          length(duplicate_metadata)
        ),
        duplicate_metadata
      )
    )
  }
  duplicate_samples <- unique(sample_ids[duplicated(sample_ids)])
  if (length(duplicate_samples) > 0L) {
    reject_formula(
      "DESIGN_SAMPLE_MISMATCH",
      format_items(
        sprintf(
          "Count-matrix header has %d duplicate sample ID(s)",
          length(duplicate_samples)
        ),
        duplicate_samples
      )
    )
  }
  missing_from_metadata <- setdiff(sample_ids, metadata_ids)
  extra_in_metadata <- setdiff(metadata_ids, sample_ids)
  if (length(missing_from_metadata) > 0L || length(extra_in_metadata) > 0L) {
    parts <- character(0)
    if (length(extra_in_metadata) > 0L) {
      parts <- c(
        parts,
        format_items(
          sprintf(
            "%d metadata sample(s) absent from count matrix (rows are not dropped automatically)",
            length(extra_in_metadata)
          ),
          extra_in_metadata
        )
      )
    }
    if (length(missing_from_metadata) > 0L) {
      parts <- c(
        parts,
        format_items(
          sprintf(
            "%d count-matrix sample(s) missing from metadata",
            length(missing_from_metadata)
          ),
          missing_from_metadata
        )
      )
    }
    reject_formula(
      "DESIGN_SAMPLE_MISMATCH",
      paste0("Sample alignment failed: ", paste(parts, collapse = "; "))
    )
  }
  row_index <- match(sample_ids, metadata_ids)
  for (j in seq_along(columns)) {
    columns[[j]] <- columns[[j]][row_index]
  }
  sample_order <- sample_ids

  contrast <- parsed_request$contrast
  contrast_reference_level <- ""
  if (isTRUE(contrast$present)) {
    contrast_column <- contrast$column
    if (!(contrast_column %in% parsed_request$column_names)) {
      reject_formula(
        "CONTRAST_COLUMN_UNKNOWN",
        sprintf(
          "Declared contrast column '%s' is not a metadata column",
          contrast_column
        )
      )
    }
    if (!(contrast_column %in% symbols)) {
      reject_formula(
        "CONTRAST_COLUMN_NOT_IN_FORMULA",
        sprintf(
          "Declared contrast column '%s' is not present in the design formula",
          contrast_column
        )
      )
    }
    if (contrast_column %in% interaction_symbols) {
      reject_formula(
        "CONTRAST_INTERACTION_UNSUPPORTED",
        sprintf(
          paste0(
            "Declared contrast column '%s' participates in a design formula ",
            "interaction ('*' or ':'); interaction contrasts are not supported ",
            "in this step"
          ),
          contrast_column
        )
      )
    }
    if (identical(contrast$numerator, contrast$denominator)) {
      reject_formula(
        "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
        sprintf(
          paste0(
            "Declared contrast numerator and denominator are both '%s' for ",
            "column '%s'; choose two distinct observed levels"
          ),
          contrast$numerator,
          contrast_column
        )
      )
    }
    declaration <- if (!is.null(column_types[[contrast_column]])) {
      column_types[[contrast_column]]
    } else {
      "undeclared"
    }
    raw_values <- as.character(columns[[contrast_column]])
    converted <- suppressWarnings(as.numeric(raw_values))
    numeric_looking <- length(raw_values) > 0L && all(!is.na(converted))
    if (
      identical(declaration, "numeric") ||
        (identical(declaration, "undeclared") && numeric_looking)
    ) {
      reject_formula(
        "CONTRAST_NUMERIC_UNSUPPORTED",
        sprintf(
          paste0(
            "Declared contrast column '%s' is numeric; numeric contrasts are ",
            "not supported in this step and remain on hold"
          ),
          contrast_column
        )
      )
    }
    observed_levels <- sort(unique(raw_values), method = "radix")
    missing_levels <- setdiff(
      c(contrast$numerator, contrast$denominator),
      observed_levels
    )
    if (length(missing_levels) > 0L) {
      shown <- utils::head(observed_levels, 5L)
      suffix <- ""
      if (length(observed_levels) > 5L) {
        suffix <- sprintf(
          "; ... and %d more",
          length(observed_levels) - 5L
        )
      }
      reject_formula(
        "CONTRAST_LEVEL_UNKNOWN",
        sprintf(
          paste0(
            "Declared contrast for column '%s' uses numerator '%s' and ",
            "denominator '%s', but missing level(s) %s are not observed; ",
            "observed levels: %s%s"
          ),
          contrast_column,
          contrast$numerator,
          contrast$denominator,
          paste(missing_levels, collapse = ", "),
          paste(shown, collapse = ", "),
          suffix
        )
      )
    }
    contrast_reference_level <- contrast$denominator
  }

  model_columns <- list()
  factor_levels <- list()
  reference_levels <- list()
  symbol_types <- list()
  symbol_declarations <- list()

  # V13 Step 4b: one column-construction code path shared by the full
  # formula's symbols and any reduced-only symbols, so the reduced matrix is
  # built with the same rows, order, types and reference levels as the full
  # one. Rejections propagate unchanged for full symbols; the reduced-only
  # loop below captures them as a reduced-side failure instead.
  build_symbol_column <- function(name) {
    raw_values <- columns[[name]]
    declaration <- if (!is.null(column_types[[name]])) {
      column_types[[name]]
    } else {
      "undeclared"
    }
    if (identical(declaration, "numeric")) {
      converted <- suppressWarnings(as.numeric(raw_values))
      bad <- which(is.na(converted) | !is.finite(converted))
      if (length(bad) > 0L) {
        items <- vapply(
          bad,
          function(idx) {
            sprintf(
              "column '%s' row %d (sample_id '%s') value '%s'",
              name,
              idx,
              sample_order[[idx]],
              raw_values[[idx]]
            )
          },
          character(1L)
        )
        reject_formula(
          "DESIGN_NUMERIC_INVALID",
          format_items(
            sprintf(
              paste0(
                "Declared numeric column '%s' has %d invalid or non-finite ",
                "value(s) that must be fixed before matrix construction"
              ),
              name,
              length(bad)
            ),
            items
          )
        )
      }
      list(
        column = converted,
        levels = NULL,
        reference = "",
        type = "numeric",
        declaration = "declared_numeric"
      )
    } else if (identical(declaration, "factor")) {
      values <- as.character(raw_values)
      levels <- sort(unique(values), method = "radix")
      reference_level <- if (length(levels) > 0L) levels[[1L]] else ""
      if (
        isTRUE(contrast$present) &&
          identical(name, contrast$column) &&
          nzchar(contrast_reference_level)
      ) {
        levels <- c(
          contrast_reference_level,
          levels[levels != contrast_reference_level]
        )
        reference_level <- contrast_reference_level
      }
      list(
        column = factor(values, levels = levels),
        levels = levels,
        reference = reference_level,
        type = "factor",
        declaration = "declared_factor"
      )
    } else {
      converted <- suppressWarnings(as.numeric(raw_values))
      numeric_looking <- length(raw_values) > 0L && all(!is.na(converted))
      if (numeric_looking) {
        items <- vapply(
          seq_along(raw_values),
          function(idx) {
            sprintf(
              "column '%s' row %d (sample_id '%s') value '%s'",
              name,
              idx,
              sample_order[[idx]],
              raw_values[[idx]]
            )
          },
          character(1L)
        )
        reject_formula(
          "COLUMN_TYPE_UNDECLARED",
          format_items(
            sprintf(
              paste0(
                "Column '%s' in the design formula looks numeric (%d value(s) ",
                "parse as numbers) but is not declared in column_types; it was ",
                "not guessed as factor or numeric"
              ),
              name,
              length(raw_values)
            ),
            items
          )
        )
      }
      parsed_numeric <- !is.na(converted)
      if (length(raw_values) > 0L && any(parsed_numeric) && any(!parsed_numeric)) {
        bad <- which(!parsed_numeric)
        items <- vapply(
          bad,
          function(idx) {
            sprintf(
              "column '%s' row %d (sample_id '%s') non-numeric value '%s'",
              name,
              idx,
              sample_order[[idx]],
              raw_values[[idx]]
            )
          },
          character(1L)
        )
        reject_formula(
          "COLUMN_TYPE_UNDECLARED",
          format_items(
            sprintf(
              paste0(
                "Column '%s' in the design formula mixes numeric and ",
                "non-numeric values (%d non-numeric of %d value(s)) but is ",
                "not declared in column_types; it was not silently treated ",
                "as text groups"
              ),
              name,
              length(bad),
              length(raw_values)
            ),
            items
          )
        )
      }
      values <- as.character(raw_values)
      levels <- sort(unique(values), method = "radix")
      reference_level <- if (length(levels) > 0L) levels[[1L]] else ""
      if (
        isTRUE(contrast$present) &&
          identical(name, contrast$column) &&
          nzchar(contrast_reference_level)
      ) {
        levels <- c(
          contrast_reference_level,
          levels[levels != contrast_reference_level]
        )
        reference_level <- contrast_reference_level
      }
      list(
        column = factor(values, levels = levels),
        levels = levels,
        reference = reference_level,
        type = "factor",
        declaration = "default_text_factor"
      )
    }
  }

  for (name in symbols) {
    built <- build_symbol_column(name)
    model_columns[[name]] <- built$column
    if (!is.null(built$levels)) {
      factor_levels[[name]] <- built$levels
      reference_levels[[name]] <- built$reference
    }
    symbol_types[[name]] <- built$type
    symbol_declarations[[name]] <- built$declaration
  }

  # V13 Step 4b: reduced-only symbols get the identical column construction;
  # a failure here is a reduced-side failure (the full matrix is unaffected
  # and is still reported). Reduced-only symbols are deliberately NOT added
  # to factor_levels/reference_levels/symbol_types/symbol_declarations,
  # which describe the full model.
  if (reduced_requested && identical(reduced_status, "not_requested")) {
    for (name in setdiff(reduced_symbols, symbols)) {
      built_ok <- tryCatch(
        {
          list(ok = TRUE, built = build_symbol_column(name))
        },
        formula_rejection = function(e) {
          list(ok = FALSE, code = e$code, message = conditionMessage(e))
        },
        error = function(e) {
          list(
            ok = FALSE,
            code = "REDUCED_DESIGN_FAILED",
            message = conditionMessage(e)
          )
        }
      )
      if (!isTRUE(built_ok$ok)) {
        reduced_status <- "failed"
        reduced_error_code <- built_ok$code
        reduced_message <- paste0(
          "Reduced formula column '",
          name,
          "' could not be built with the same rules as the full design ",
          "matrix: ",
          built_ok$message
        )
        break
      }
      model_columns[[name]] <- built_ok$built$column
    }
  }

  model_data <- data.frame(row.names = seq_len(n_rows))
  for (name in symbols) {
    model_data[[name]] <- model_columns[[name]]
  }

  old_contrasts <- getOption("contrasts")
  on.exit(options(contrasts = old_contrasts), add = TRUE)
  options(contrasts = c("contr.treatment", "contr.poly"))

  parsed_formula <- parse(text = parsed_request$formula_text, keep.source = FALSE)
  formula_object <- parsed_formula[[1L]]
  class(formula_object) <- "formula"
  attr(formula_object, ".Environment") <- baseenv()

  design_matrix <- tryCatch(
    model.matrix(formula_object, data = model_data, na.action = na.fail),
    error = function(e) {
      reject_formula(
        "DESIGN_MATRIX_FAILED",
        paste0("model.matrix() failed: ", conditionMessage(e))
      )
    }
  )
  if (!is.matrix(design_matrix) || nrow(design_matrix) != n_rows) {
    reject_formula(
      "DESIGN_MATRIX_FAILED",
      "model.matrix() returned a matrix with an unexpected number of rows"
    )
  }
  if (!all(is.finite(design_matrix))) {
    reject_formula(
      "DESIGN_MATRIX_FAILED",
      "Design matrix contains non-finite entries after model.matrix()"
    )
  }

  n <- nrow(design_matrix)
  p <- ncol(design_matrix)
  rank_tolerance <- 1e-7
  if (p == 0L) {
    rank <- 0L
    rank_lo <- 0L
    rank_hi <- 0L
  } else {
    qr_fit <- qr(design_matrix, LAPACK = FALSE, tol = rank_tolerance)
    rank <- as.integer(qr_fit$rank)
    # Arbitrary engineering sensitivity probe (factor 10 either side of the
    # project default tolerance 1e-7); not from a paper or R documentation;
    # needs review. A rank change under this probe flags review, never an
    # automatic rank change.
    rank_lo <- as.integer(
      qr(design_matrix, LAPACK = FALSE, tol = rank_tolerance / 10)$rank
    )
    rank_hi <- as.integer(
      qr(design_matrix, LAPACK = FALSE, tol = rank_tolerance * 10)$rank
    )
  }
  residual_df <- n - rank
  unstable_rank <- (rank_lo != rank) || (rank_hi != rank)
  coefficients <- if (is.null(colnames(design_matrix))) {
    character(0)
  } else {
    colnames(design_matrix)
  }

  # V13 Step 4b: reduced design matrix, rank and nested check. The reduced
  # matrix uses the same rows, order, column types and reference levels as
  # the full matrix (shared build_symbol_column above), the same contrasts
  # option set above, and the same QR method and tolerance (1e-7) as the
  # full rank computation. Any failure here sets reduced_status "failed"
  # and never changes the full-matrix response above.
  if (reduced_requested && identical(reduced_status, "not_requested")) {
    model_data_reduced <- data.frame(row.names = seq_len(n_rows))
    for (name in reduced_symbols) {
      model_data_reduced[[name]] <- model_columns[[name]]
    }
    parsed_reduced <- tryCatch(
      parse(text = reduced_formula_text, keep.source = FALSE),
      error = function(e) NULL
    )
    reduced_formula_object <- NULL
    if (!is.null(parsed_reduced)) {
      reduced_formula_object <- parsed_reduced[[1L]]
      class(reduced_formula_object) <- "formula"
      attr(reduced_formula_object, ".Environment") <- baseenv()
    }
    reduced_matrix <- if (is.null(reduced_formula_object)) {
      NULL
    } else {
      tryCatch(
        model.matrix(
          reduced_formula_object,
          data = model_data_reduced,
          na.action = na.fail
        ),
        error = function(e) NULL
      )
    }
    if (
      is.null(reduced_matrix) || !is.matrix(reduced_matrix) ||
        nrow(reduced_matrix) != n_rows
    ) {
      reduced_status <- "failed"
      reduced_error_code <- "REDUCED_DESIGN_FAILED"
      reduced_message <- paste0(
        "model.matrix() for the reduced formula could not be built (parse ",
        "or matrix construction failed, or an unexpected shape was ",
        "returned); the full design matrix result is unaffected"
      )
    } else if (!all(is.finite(reduced_matrix))) {
      reduced_status <- "failed"
      reduced_error_code <- "REDUCED_DESIGN_FAILED"
      reduced_message <- paste0(
        "Reduced design matrix contains non-finite entries after ",
        "model.matrix(); the full design matrix result is unaffected"
      )
    } else {
      reduced_p <- ncol(reduced_matrix)
      reduced_coefficients <- if (is.null(colnames(reduced_matrix))) {
        character(0)
      } else {
        colnames(reduced_matrix)
      }
      if (reduced_p == 0L) {
        # Edge case: a reduced model with no design columns gives a
        # zero-column matrix whose column space is {0}, which is nested in
        # any full model's column space by definition. The literal cbind
        # criterion below is degenerate for zero columns, so this special
        # case records nested "true" directly. Arbitrary edge-case handling;
        # needs review.
        reduced_rank <- 0L
        nested <- "true"
      } else {
        reduced_rank <- as.integer(
          qr(reduced_matrix, LAPACK = FALSE, tol = rank_tolerance)$rank
        )
        # Task-specified nested criterion: rank(cbind(X_full, X_reduced)) ==
        # rank(X_full) under the same QR method and tolerance (1e-7) used
        # for the full rank above.
        combined_rank <- as.integer(
          qr(
            cbind(design_matrix, reduced_matrix),
            LAPACK = FALSE,
            tol = rank_tolerance
          )$rank
        )
        nested <- if (combined_rank == rank) "true" else "false"
      }
      # May be negative when the reduced model spans directions the full
      # model does not; that is a recorded value, not an error.
      rank_difference <- rank - reduced_rank
      reduced_status <- "ok"
    }
  }

  # V13 Step 3b: contrast estimability check. For an accepted contrast the
  # contrast vector c is built from the design-matrix columns and tested for
  # membership in the row space of X: rank(rbind(X, c)) == rank(X), under the
  # same QR method and tolerance (1e-7) used for the full rank above. The
  # denominator is the reference level and the numerator a non-reference
  # observed level, so numerator minus denominator is the treatment-contrast
  # coefficient named make.names(paste0(column, numerator)); the matching
  # column is found by exact 0/1 value match against that indicator (the
  # intercept is all-1 and never matches). Any failure here sets
  # estimability_status "failed" and never changes the full-matrix response.
  if (isTRUE(contrast$present)) {
    contrast_raw_values <- as.character(columns[[contrast$column]])
    indicator <- as.numeric(contrast_raw_values == contrast$numerator)
    name_match <- make.names(paste0(contrast$column, contrast$numerator))
    value_matches <- integer(0)
    if (p > 0L) {
      for (j in seq_len(p)) {
        # design_matrix[, j] extracts column j; design_matrix[[j]] would be
        # linear (element) indexing into the matrix, which is wrong here.
        if (all(design_matrix[, j] == indicator)) {
          value_matches <- c(value_matches, j)
        }
      }
    }
    if (length(value_matches) == 0L) {
      estimability_status <- "failed"
      estimability_error_code <- "CONTRAST_ESTIMABILITY_VECTOR_NOT_FOUND"
      estimability_message <- paste0(
        "no design-matrix column matched the numerator indicator vector, so ",
        "the contrast vector could not be built; the full design matrix ",
        "result is unaffected"
      )
    } else {
      if (length(coefficients) >= value_matches[[1L]]) {
        reported <- if (name_match %in% coefficients[value_matches]) {
          name_match
        } else {
          coefficients[[value_matches[[1L]]]]
        }
      } else {
        reported <- ""
      }
      c_vector <- numeric(p)
      c_vector[[value_matches[[1L]]]] <- 1
      contrast_rank <- as.integer(
        qr(
          rbind(design_matrix, c_vector),
          LAPACK = FALSE,
          tol = rank_tolerance
        )$rank
      )
      estimable <- contrast_rank == rank
      estimability_coefficient <- reported
      estimability_status <- "ok"
    }
  }

  list(
    status = "ok",
    error_code = "",
    message = "",
    symbols = symbols,
    n = as.character(n),
    p = as.character(p),
    rank = as.character(rank),
    residual_df = as.character(residual_df),
    coefficient_names = coefficients,
    sample_order = sample_order,
    factor_levels = factor_levels,
    reference_levels = reference_levels,
    symbol_types = symbol_types,
    symbol_declarations = symbol_declarations,
    contrast_coding = "contr.treatment",
    contrast_applied = if (isTRUE(contrast$present)) "true" else "false",
    contrast_column = if (isTRUE(contrast$present)) contrast$column else "",
    contrast_numerator = if (isTRUE(contrast$present)) contrast$numerator else "",
    contrast_denominator = if (isTRUE(contrast$present)) contrast$denominator else "",
    contrast_reference_level = contrast_reference_level,
    rank_tolerance = format(rank_tolerance, scientific = FALSE),
    unstable_rank = unstable_rank,
    qr_method = "qr(X, LAPACK=FALSE, tol=1e-7)",
    scaling = "none; columns used as supplied, no centering or standardization",
    units = "unitless design-matrix coding derived from declared metadata columns",
    reduced_status = reduced_status,
    reduced_error_code = reduced_error_code,
    reduced_message = reduced_message,
    reduced_p = if (is.null(reduced_p)) "" else as.character(reduced_p),
    reduced_rank = if (is.null(reduced_rank)) "" else as.character(reduced_rank),
    nested = nested,
    rank_difference = if (is.null(rank_difference)) "" else as.character(rank_difference),
    reduced_coefficient_names = reduced_coefficients,
    estimability_status = estimability_status,
    estimability_error_code = estimability_error_code,
    estimability_message = estimability_message,
    estimable = if (is.null(estimable)) "" else if (estimable) "true" else "false",
    contrast_rank = if (is.null(contrast_rank)) "" else as.character(contrast_rank),
    estimability_coefficient = estimability_coefficient
  )
}

build_design_matrix_request <- function(req) {
  validation <- validate_formula_request(req)
  if (!identical(validation$status, "ok")) {
    return(list(
      status = validation$status,
      error_code = validation$error_code,
      message = validation$message,
      symbols = validation$symbols
    ))
  }
  tryCatch(
    build_design_matrix_core(
      req,
      validation$symbols,
      validation$interaction_symbols
    ),
    formula_rejection = function(e) {
      list(
        status = "rejected",
        error_code = e$code,
        message = conditionMessage(e),
        symbols = validation$symbols
      )
    },
    error = function(e) {
      list(
        status = "error",
        error_code = "HELPER_INTERNAL_ERROR",
        message = conditionMessage(e),
        symbols = validation$symbols
      )
    }
  )
}

main <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) != 2L) {
    cat("Usage: Rscript --vanilla r_helper.R <request> <response>\n", file = stderr())
    quit(status = 1L, save = "no")
  }
  request_path <- args[[1L]]
  response_path <- args[[2L]]
  status <- tryCatch(
    {
      req <- read_request(request_path)
      action <- if (is.null(req$action)) "" else req$action
      runtime_fields <- list(
        r_version_hex = hex_encode(R.version.string),
        r_platform_hex = hex_encode(R.version$platform)
      )
      if (identical(action, "probe")) {
        info <- deseq2_info()
        base_fields <- c(
          runtime_fields,
          list(
            deseq2_available = if (isTRUE(info$available)) "true" else "false",
            deseq2_version_hex = hex_encode(info$version)
          )
        )
        if (!identical(1L + 1L, 2L)) {
          stop("smoke arithmetic check failed")
        }
        fields <- c(
          list(status = "ok", smoke_ok = "true", formula_valid = "false"),
          base_fields
        )
        write_response(response_path, fields)
        return(0L)
      }
      if (identical(action, "build_design_matrix")) {
        base_fields <- c(
          runtime_fields,
          list(deseq2_available = "not_checked", deseq2_version_hex = "")
        )
        built <- build_design_matrix_request(req)
        if (identical(built$status, "ok")) {
          fields <- c(
            list(
              status = "ok",
              smoke_ok = "true",
              formula_valid = "true",
              error_code = "",
              message_hex = "",
              symbols_hex = encode_symbols(built$symbols),
              n = built$n,
              p = built$p,
              rank = built$rank,
              residual_df = built$residual_df,
              coefficient_names_hex = encode_symbols(built$coefficient_names),
              sample_order_hex = encode_symbols(built$sample_order),
              factor_levels_hex = encode_named_lists(built$factor_levels),
              reference_levels_hex = encode_named_strings(built$reference_levels),
              symbol_types_hex = encode_named_strings(built$symbol_types),
              symbol_declarations_hex = encode_named_strings(built$symbol_declarations),
              contrast_coding_hex = hex_encode(built$contrast_coding),
              contrast_applied = built$contrast_applied,
              contrast_column_hex = hex_encode(built$contrast_column),
              contrast_numerator_hex = hex_encode(built$contrast_numerator),
              contrast_denominator_hex = hex_encode(built$contrast_denominator),
              contrast_reference_level_hex = hex_encode(built$contrast_reference_level),
              rank_tolerance = built$rank_tolerance,
              unstable_rank = if (isTRUE(built$unstable_rank)) "true" else "false",
              qr_method_hex = hex_encode(built$qr_method),
              scaling_hex = hex_encode(built$scaling),
              units_hex = hex_encode(built$units),
              reduced_status = built$reduced_status,
              reduced_error_code = built$reduced_error_code,
              reduced_message_hex = hex_encode(built$reduced_message),
              reduced_p = built$reduced_p,
              reduced_rank = built$reduced_rank,
              nested = built$nested,
              rank_difference = built$rank_difference,
              reduced_coefficient_names_hex = encode_symbols(
                built$reduced_coefficient_names
              ),
              estimability_status = built$estimability_status,
              estimability_error_code = built$estimability_error_code,
              estimability_message_hex = hex_encode(built$estimability_message),
              estimable = built$estimable,
              contrast_rank = built$contrast_rank,
              estimability_coefficient_hex = hex_encode(
                built$estimability_coefficient
              )
            ),
            base_fields
          )
          write_response(response_path, fields)
        } else if (identical(built$status, "rejected")) {
          fields <- c(
            list(
              status = "rejected",
              smoke_ok = "true",
              formula_valid = "false",
              symbols_hex = encode_symbols(built$symbols),
              error_code = built$error_code,
              message_hex = hex_encode(built$message)
            ),
            base_fields
          )
          write_response(response_path, fields)
        } else {
          fields <- c(
            list(
              status = "error",
              smoke_ok = "true",
              formula_valid = "false",
              symbols_hex = encode_symbols(built$symbols),
              error_code = built$error_code,
              message_hex = hex_encode(built$message)
            ),
            base_fields
          )
          write_response(response_path, fields)
          return(1L)
        }
        return(0L)
      }
      if (!identical(action, "validate_formula")) {
        stop("unsupported action")
      }
      base_fields <- c(
        runtime_fields,
        list(deseq2_available = "not_checked", deseq2_version_hex = "")
      )
      validation <- validate_formula_request(req)
      if (identical(validation$status, "ok")) {
        fields <- c(
          list(
            status = "ok",
            smoke_ok = "true",
            formula_valid = "true",
            symbols_hex = encode_symbols(validation$symbols),
            interaction_symbols_hex = encode_symbols(validation$interaction_symbols),
            error_code = "",
            message_hex = ""
          ),
          base_fields
        )
        write_response(response_path, fields)
      } else if (identical(validation$status, "rejected")) {
        fields <- c(
          list(
            status = "rejected",
            smoke_ok = "true",
            formula_valid = "false",
            symbols_hex = encode_symbols(validation$symbols),
            interaction_symbols_hex = encode_symbols(validation$interaction_symbols),
            error_code = validation$error_code,
            message_hex = hex_encode(validation$message)
          ),
          base_fields
        )
        write_response(response_path, fields)
      } else {
        fields <- c(
          list(
            status = "error",
            smoke_ok = "true",
            formula_valid = "false",
            symbols_hex = "",
            error_code = validation$error_code,
            message_hex = hex_encode(validation$message)
          ),
          base_fields
        )
        write_response(response_path, fields)
        return(1L)
      }
      0L
    },
    error = function(e) {
      fields <- list(
        status = "error",
        smoke_ok = "false",
        formula_valid = "false",
        symbols_hex = "",
        error_code = "HELPER_ERROR",
        message_hex = hex_encode(conditionMessage(e)),
        r_version_hex = "",
        r_platform_hex = "",
        deseq2_available = "unknown",
        deseq2_version_hex = ""
      )
      try(write_response(response_path, fields), silent = TRUE)
      1L
    }
  )
  quit(status = status, save = "no")
}

main()
