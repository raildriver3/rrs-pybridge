#!/usr/bin/env bash
# Builds ONLY the pybridge plugin and its minimum set of RRS deps.
# Used by CI to produce drop-in pybridge.so / pybridge.dll without needing
# OpenSceneGraph / SFML / sound-manager / route_editor / viewer / launcher.
#
# Usage: build_pybridge_only.sh <RRS_BRANCH>   (default: v1.9.0-devel)
set -euo pipefail

RRS_BRANCH="${1:-v1.9.0-devel}"
PYBRIDGE_REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WORK_DIR="${WORK_DIR:-$PWD/_pybridge_build}"

mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

if [ ! -d RRS ]; then
    git clone --branch "$RRS_BRANCH" --depth 1 https://github.com/maisvendoo/RRS.git
fi
cd RRS

# Apply our integration patch (idempotent).
if ! git log --oneline | grep -q "Add pybridge plugin"; then
    git apply --whitespace=nowarn "$PYBRIDGE_REPO_DIR/integrate-into-RRS.patch"
fi

# Replace the top-level CMakeLists with a stripped one that only configures
# the modules pybridge actually depends on. The originals stay on disk; CMake
# just doesn't descend into them.
cat > CMakeLists.txt <<'CMAKE_EOF'
cmake_minimum_required(VERSION 3.16)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

project(RRS_pybridge_only VERSION 1.9.0)

add_subdirectory(CfgReader)
add_subdirectory(libJournal)
add_subdirectory(filesystem)

add_subdirectory(simulator/physics)
add_subdirectory(simulator/solver)
add_subdirectory(simulator/device)

add_subdirectory(simulator/pybridge)
CMAKE_EOF

mkdir -p build
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release "$@"
cmake --build build --target pybridge -j

# Locate the produced binary so caller can copy it.
echo
echo "==== pybridge build artefacts ===="
find . -name "pybridge.so" -o -name "pybridge.dll" 2>/dev/null
