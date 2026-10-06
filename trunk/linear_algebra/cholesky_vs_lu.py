import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
# import sksparse.cholmod as cholmod  # pip install scikit-sparse
from scipy.sparse.linalg import splu, spilu, gmres, spsolve_triangular
import time

size = 5000
density = 0.0001
A = sp.random(size, size, density=density)
A = A + A.T + size * sp.eye(size)  # Make SPD
b = np.random.rand(size)

# Timing Sparse Cholesky (CHOLMOD)
start = time.time()
x_chol = spsolve_triangular(A, b)
print(f"Sparse Cholesky time: {time.time() - start:.4f}s")

# Timing Sparse LU (SuperLU)
start = time.time()
lu = spla.splu(A.tocsc())
x_lu = lu.solve(b)
print(f"Sparse LU time: {time.time() - start:.4f}s")
