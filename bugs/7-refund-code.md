# Support status code R

The legacy system uses `R` for payments that were returned by the bank, so the customer
still owes the money. Rows with `R` were rejected as "unknown status". This change
converts them.
