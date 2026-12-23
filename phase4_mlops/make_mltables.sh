#!/usr/bin/env bash
# Phase 4.1 - wrap each chronological split CSV in an MLTable folder for Azure ML AutoML.
# Result: data/automl/{train,valid,test}/  each containing <name>.csv + an MLTable file.
set -euo pipefail
for part in train valid test; do
  mkdir -p "data/automl/$part"
  cp "data/automl/$part.csv" "data/automl/$part/$part.csv"
  cat > "data/automl/$part/MLTable" << YAML
paths:
  - file: ./$part.csv
transformations:
  - read_delimited:
      delimiter: ','
      encoding: 'utf8'
      header: all_files_same_headers
YAML
  echo "created data/automl/$part/ -> $(ls data/automl/$part | tr '\n' ' ')"
done
