# Run the five Woodhen scenarios in rPVA for comparison with studies/woodhen.
#
#   Rscript --vanilla scripts/woodhen_rpva_reference.R <rPVA checkout> [variant] [reps]
#
# Variants: "as_is"; "class_load" keeps the class-specific lethal equivalents while purging;
# "class_load_unrestricted" also switches off the sex-ratio limit on breeding.
# rPVA fixed the class-specific load in aebd3da, so from that commit "as_is" equals "class_load".
# Counts are females only. Needs the yaml package. The rPVA checkout is only read.
args <- commandArgs(TRUE)
root <- args[1]
variant <- if (length(args) > 1) args[2] else "as_is"
reps <- if (length(args) > 2) as.integer(args[3]) else 1000L
stopifnot(variant %in% c("as_is", "class_load", "class_load_unrestricted"))

files <- c("pva_helpers", "spec_validation", "temporal_profiles", "read_spec",
           "quasi_extinction", "recruit", "survival", "genetics", "catastrophe", "density_K",
           "removal", "release", "run_pva_core_helpers", "run_pva_core")
library(yaml)
for (f in files) source(file.path(root, "R", paste0(f, ".R")))

if (variant != "as_is") {
  code <- deparse(genetic_update, width.cutoff = 500L)
  fixed <- sub("([^p])max\\(0, LE \\*", "\\1pmax(0, LE *", code)
  stopifnot(any(grepl("pmax(0, LE *", fixed, fixed = TRUE)))
  genetic_update <- eval(parse(text = fixed))
}

dir <- file.path(root, "inst", "extdata", "woodhen")
for (scen in c("01_no_mgmt", "02_pig_control", "03_captive_pig", "04_rodent_eradication",
               "05_future_baseline")) {
  spec <- validate_full_pva_spec(modifyList(
    read_spec(file.path(dir, "_woodhen_base.yaml")),
    read_spec(file.path(dir, paste0(scen, ".yaml")))
  ))
  if (variant == "class_load_unrestricted") spec$monogamy <- FALSE
  end <- run_pva_core(spec, reps = reps, seed = 123)$Nend
  alive <- end[end > 0]
  cat(sprintf("%s,%s,%d,%.3f,%g\n", variant, scen, reps, mean(end == 0),
              if (length(alive)) median(alive) else NA))
}
