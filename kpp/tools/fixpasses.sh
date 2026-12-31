#!/bin/bash
# kpp's fix passes over the converted tree, in the order kovarex/OpenTTD's kpp/tools/fixpasses.sh and
# kpp-UnrealEngine's kpp/run-core.sh run them: explicit by default twice, null, this, this as a reference, unused,
# static members and overrides twice; then explicit by default and null in the instances of the templates. Each pass
# checks the tree (a test build's, --tests, with the C imports' folders) in both configurations side by side, since what
# one of them alone has is checked in that one, and writes the fixes the errors name: kpp's errors end with the fix where
# the converter, reading C++, could not know it (a braced argument's type, a conversion that kpp takes only when marked
# implicit). A fix whose text is not where its error points is not applied (the tools' rule: never a guess).
# usage: fixpasses.sh KPP KPP_CHECKOUT OUT LOGDIR CINCLUDE_LIST [OPTION...]   (OUT is changed in place)
#   KPP_CHECKOUT  a checkout of kovarex/kpp: programs/factorio/apply-fixes.py, tools/ports/fix-null.py,
#                 tools/unused/fix.py
#   CINCLUDE_LIST the folders kpp --check imports the C libraries' headers from, one per line (run.sh's cinclude.txt)
#   OPTION        more of kpp's options for each check: the libraries of kpp's that the converted code uses
# The last pass goes on to the code generation (--keep-going), whatever the front end found: it makes the instances of
# the templates, 13 GB for the whole of Blender in each configuration.
[ $# -ge 5 ] || { echo "usage: fixpasses.sh KPP KPP_CHECKOUT OUT LOGDIR CINCLUDE_LIST [OPTION...]"; exit 2; }
K=$1; F=$2/programs/factorio; U=$2/tools/unused/fix.py; NULLS=$2/tools/ports/fix-null.py; OUT=$3; L=$4
mkdir -p "$L"
folders=()
while read -r folder; do folders+=(--cinclude "$folder"); done < "$5"
shift 5; folders+=("$@")
check() { # NAME OPTION...: LOGDIR/fix-NAME.txt, the errors of the check in debug and in release, each once
  local file=$L/fix-$1 debug
  shift
  for debug in true false; do
    "$K" "${folders[@]}" --diagnostic-columns --errors 0 --tests --config debug=$debug --check "$@" "$OUT" \
      > /dev/null 2> "$file-debug-$debug.txt" &
  done
  wait
  awk '!seen[$0]++' "$file-debug-true.txt" "$file-debug-false.txt" > "$file.txt"
}
for r in 1 2; do
  check ebd-$r --this-pointer --unresolved 0
  echo "explicit by default $r: $(python3 -I "$F/apply-fixes.py" "$L/fix-ebd-$r.txt" | tail -1)"
done
check null --this-pointer --zero-null-warnings
echo "null: $(python3 -I "$NULLS" "$L/fix-null.txt" "$OUT" | tail -1)"
check this --this-pointer --this-warnings --unresolved 0
echo "this: $(python3 -I "$F/apply-fixes.py" --this "$L/fix-this.txt" | tail -1)"
echo "this as a reference: $("$K" --convert-this-reference "$OUT" | tail -1)"
check unused --unused-checks --unresolved 0
echo "unused: $(python3 -I "$U" "$OUT" "$L/fix-unused.txt" | tail -1)"
for r in 1 2; do
  check static-$r
  grep -E "is a static member: write|is a member function: write|is a data member: write" "$L/fix-static-$r.txt" \
    | sed 's/ (design.md 23c)$//; s/: error: /: warning: /' > "$L/fix-static-$r-w.txt"
  echo "static members $r: $(python3 -I "$F/apply-fixes.py" --this "$L/fix-static-$r-w.txt" | tail -1)"
  grep -E "overrides a virtual function: write|where its C function takes a .*: write" "$L/fix-static-$r.txt" \
    | sed 's/$/ (design.md "Explicit by default")/' > "$L/fix-override-$r.txt"
  echo "overrides $r: $(python3 -I "$F/apply-fixes.py" "$L/fix-override-$r.txt" | tail -1)"
done
# What only an instance shows: an argument's braces whose type its template's parameters name, a `+=` on a string, a
# literal 0 for a pointer. A function that a fix repaired makes its own calls' instances only then, so until a check names
# no fix more. The two kinds of fixes in turns: each is written at the columns of the check that named it.
for r in 1 2 3 4 5 6; do
  check instances-$r --keep-going
  fixes=$(python3 -I "$F/apply-fixes.py" "$L/fix-instances-$r.txt" | grep ' fixes applied in ')
  echo "in templates' instances $r: $fixes"
  [[ $fixes == *": 0 fixes applied"* ]] || continue
  sed -n 's/: error: \(the literal 0\|an integer 0, `[A-Za-z_0-9]*`,\) is no pointer/: warning: \1 is no pointer/p' \
    "$L/fix-instances-$r.txt" > "$L/fix-instances-$r-null.txt"
  zeros=$(python3 -I "$NULLS" "$L/fix-instances-$r-null.txt" "$OUT" | tail -1)
  echo "null in templates' instances $r: $zeros"
  [[ $zeros == *": 0 literal 0s written"* ]] && break
done
