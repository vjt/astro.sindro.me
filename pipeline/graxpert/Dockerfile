# GraXpert's network on the R9700: imgvid-rocm7 (torch 2.14.1+rocm7.14) and onnx2torch, which turns model.onnx into a torch module.
# --no-deps: or pip puts PyPI's CUDA torch in the place of the ROCm one. onnxruntime only to compare, on the CPU.
FROM imgvid-rocm7
RUN uv pip install --system --no-cache --no-deps onnx2torch onnx ml_dtypes protobuf typing_extensions onnxruntime flatbuffers \
 && python -c "import torch, onnx, onnx2torch, onnxruntime; assert torch.version.hip; print(torch.__version__, onnx.__version__)"
