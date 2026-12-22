"""Isolated CUDA driver test. Synchronous copies between pinned memory and one GPU."""

import ctypes as c, json, statistics, time, os

lib = c.WinDLL(os.path.join(os.environ["SystemRoot"], "System32", "nvcuda.dll"))


def call(name, *args):
    status = getattr(lib, name)(*args)
    if status:
        raise RuntimeError(f"{name}: CUDA error {status}")


call("cuInit", 0)
n = c.c_int()
call("cuDeviceGetCount", c.byref(n))
if n.value != 1:
    raise RuntimeError("GPU isolation failed")
dev = c.c_int()
call("cuDeviceGet", c.byref(dev), 0)
ctx = c.c_void_p()
call("cuDevicePrimaryCtxRetain", c.byref(ctx), dev)
call("cuCtxSetCurrent", ctx)
host = c.c_void_p()
gpu = c.c_uint64()
size = c.c_size_t(64 * 1024 * 1024)
try:
    call("cuMemAllocHost_v2", c.byref(host), size)
    call("cuMemAlloc_v2", c.byref(gpu), size)
    c.memset(host, 91, size.value)
    result = {}
    for name, dst, src in [("HtoD", gpu, host), ("DtoH", host, gpu)]:
        fn = "cuMemcpy" + name + "_v2"
        call(fn, dst, src, size)
        samples = []
        for i in range(7):
            start = time.perf_counter()
            call(fn, dst, src, size)
            samples.append(size.value / (time.perf_counter() - start) / 1e9)
        result[name] = round(statistics.median(samples), 3)
    print(json.dumps(result))
finally:
    if gpu.value:
        call("cuMemFree_v2", gpu)
    if host.value:
        call("cuMemFreeHost", host)
    call("cuDevicePrimaryCtxRelease_v2", dev)
