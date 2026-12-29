"""The noise floor of a long text: floor.py CLEAN NOISY. The measure is that of src/check.blood, for every 1,024 positions."""
import sys
import numpy as np
def read(path):
    b = np.fromfile(path, "<u4"); n, first = b[1], b[3]
    r = b[4 + n:].reshape(-1, 32)
    return first, r[:, :16], r[:, 16:].copy().view("<f4").astype("f8")
first, top, q = read(sys.argv[1])
_, same, p = read(sys.argv[2])
assert (top == same).all()
rq, rp = (np.maximum(1 - np.exp(x).sum(-1), 1e-6) for x in (q, p))
d = np.minimum((np.exp(q) * (q - p)).sum(-1) + rq * np.log(rq / rp), 0.1)
for i in range(0, len(d), 1024):
    print(f"from {first + i}: {d[i:i + 1024].mean():.5f}")
b = 8192 - first
if 0 < b < len(d):
    print(f"before 8192: {d[:b].mean():.5f}, after: {d[b:].mean():.5f}")
