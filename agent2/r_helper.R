#!/usr/bin/env Rscript

# Fixed R helper for Agent 2 V13 Step 1a.
# Usage: Rscript --vanilla r_helper.R <request-file> <response-file>
#
# Security boundary:
# - Formula text is parsed in R and its AST is restricted BEFORE any evaluation.
# - This helper never calls eval(), source(), system(), or model.matrix() on
#   user input. Formula text is only passed to parse(text = ...) and inspected.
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

  add_symbol <- function(name) {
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
  }

  walk_node <- function(node) {
    if (is.null(node)) {
      reject_formula("FORMULA_UNSAFE", "NULL is not allowed in design formulas")
    }
    if (is.symbol(node)) {
      add_symbol(as.character(node))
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
        walk_node(node[[2L]])
        walk_node(node[[3L]])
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
      list(status = "ok", symbols = used, message = "")
    },
    formula_rejection = function(e) {
      list(
        status = "rejected",
        error_code = e$code,
        symbols = used,
        message = conditionMessage(e)
      )
    },
    error = function(e) {
      list(
        status = "error",
        error_code = "HELPER_INTERNAL_ERROR",
        symbols = used,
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
      message = format_items(
        "Non-finite values in formula columns",
        nonfinite_items
      )
    ))
  }
  list(
    status = "ok",
    symbols = result$symbols,
    message = ""
  )
}

encode_symbols <- function(symbols) {
  if (!length(symbols)) {
    return("")
  }
  paste(vapply(symbols, hex_encode, character(1L)), collapse = ",")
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
