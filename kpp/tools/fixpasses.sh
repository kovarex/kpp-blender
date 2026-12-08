#!/bin/bash
# kpp's fix passes over the converted tree, in the order kovarex/OpenTTD's kpp/tools/fixpasses.sh and
# kpp-UnrealEngine's kpp/run-core.sh run them: explicit by default twice, null, this, this as a reference, unused,
# static members and overrides twice. Each pass checks the tree (a test build's, --tests, with the C imports' folders)
# and writes the fixes its errors name: kpp's errors end with the fix where the converter, reading C++, could not
# know it (a braced argument's type, a conversion that kpp takes only when marked implicit). A fix whose text is not
# where its error points is not applied (the tools' rule: never a guess).
# usage: fixpasses.sh KPP KPP_CHECKOUT OUT LOGDIR CINCLUDE_LIST   (OUT is changed in place)
#   KPP_CHECKOUT  a checkout of kovarex/kpp: programs/factorio/apply-fixes.py, tools/ports/fix-null.py,
#                 tools/unused/fix.py
#   CINCLUDE_LIST the folders kpp --check imports the C libraries' headers from, one per line (run.sh's cinclude.txt)
# Unlike OpenTTD's, no pass builds the IR: kpp generates no code for a program the front end finds errors in.
[ $# -eq 5 ] || { echo "usage: fixpasses.sh KPP KPP_CHECKOUT OUT LOGDIR CINCLUDE_LIST"; exit 2; }
K=$1; F=$2/programs/factorio; U=$2/tools/unused/fix.py; NULLS=$2/tools/ports/fix-null.py; OUT=$3; L=$4
mkdir -p "$L"
folders=()
while read -r folder; do folders+=(--cinclude "$folder"); done < "$5"
check() { "$K" "${folders[@]}" --diagnostic-columns --errors 0 --tests --check "$@" "$OUT" > /dev/null; }
for r in 1 2; do
  check --this-pointer --unresolved 0 2> "$L/fix-ebd-$r.txt"
  echo "explicit by default $r: $(python3 -I "$F/apply-fixes.py" "$L/fix-ebd-$r.txt" | tail -1)"
done
check --this-pointer --zero-null-warnings 2> "$L/fix-null.txt"
echo "null: $(python3 -I "$NULLS" "$L/fix-null.txt" "$OUT" | tail -1)"
check --this-pointer --this-warnings --unresolved 0 2> "$L/fix-this.txt"
echo "this: $(python3 -I "$F/apply-fixes.py" --this "$L/fix-this.txt" | tail -1)"
echo "this as a reference: $("$K" --convert-this-reference "$OUT" | tail -1)"
check --unused-checks --unresolved 0 2> "$L/fix-unused.txt"
echo "unused: $(python3 -I "$U" "$OUT" "$L/fix-unused.txt" | tail -1)"
for r in 1 2; do
  check 2> "$L/fix-static-$r.txt"
  grep -E "is a static member: write|is a member function: write|is a data member: write" "$L/fix-static-$r.txt" \
    | sed 's/ (design.md 23c)$//; s/: error: /: warning: /' > "$L/fix-static-$r-w.txt"
  echo "static members $r: $(python3 -I "$F/apply-fixes.py" --this "$L/fix-static-$r-w.txt" | tail -1)"
  grep -E "overrides a virtual function: write|where its C function takes a .*: write" "$L/fix-static-$r.txt" \
    | sed 's/$/ (design.md "Explicit by default")/' > "$L/fix-override-$r.txt"
  echo "overrides $r: $(python3 -I "$F/apply-fixes.py" "$L/fix-override-$r.txt" | tail -1)"
done
