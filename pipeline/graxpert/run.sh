#!/bin/bash
# run.sh IN.fits OUT.fits [IN OUT ...]   gx.py in its container, on the R9700, without network. Paths under out/. Exit 3: the GPU is taken, try later (gpu.sh says by whom).
cd "$(dirname "$0")/.." || exit 1; export PATH=$PATH:/userdata/system/bin; D=$PWD; . /userdata/ai/gpu.sh; gpu_select || exit 3
docker run --rm --name graxpert "${GPU_ARGS[@]}" --network none -v "$D/graxpert:/gx:ro" -v "$D/graxpert/model:/model:ro" -v "$D/out:$D/out" graxpert-rocm python /gx/gx.py "$@" 2>&1 | grep -v 'xnack\|rocSHMEM'
exit "${PIPESTATUS[0]}"
