# BSD 3-Clause License
#
# Copyright (c) 2025, Miguel Dovale
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# 3. Neither the name of the copyright holder nor the names of its
#    contributors may be used to endorse or promote products derived from this
#    software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
"""
Relaxed vector fitting of tabulated frequency responses.

This module is an independent implementation of the published algorithm.
It is not a transcription of the SINTEF MATLAB routine or of any later
Python port of that routine.

The model is a sum of partial fractions

    F(s) ≈ Σ r_n / (s - p_n) + D + s E

Pole relocation follows Gustavsen and Semlyen, IEEE Trans. Power Delivery,
vol. 14, no. 3, 1999. The high-frequency constraint on the scaling
function is replaced by the relaxed summation condition of Gustavsen,
IEEE Trans. Power Delivery, vol. 21, no. 3, 2006. One call relocates the
starting poles once and, unless skipped, solves for the residues.
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple, Union

import numpy as np
from numpy.typing import ArrayLike, NDArray

opts: Dict[str, Any] = {
    "symm_mat": False,
    "RMO_data": True,
    "relax": True,
    "stable": True,
    "asymp": 2,
    "skip_pole": False,
    "skip_res": False,
    "cmplx_ss": True,
    "spy1": False,
    "spy2": True,
    "logx": True,
    "logy": True,
    "errplot": True,
    "phaseplot": False,
    "legend": True,
}

_BOOL_KEYS = (
    "symm_mat",
    "RMO_data",
    "relax",
    "stable",
    "skip_pole",
    "skip_res",
    "cmplx_ss",
    "spy1",
    "spy2",
    "logx",
    "logy",
    "errplot",
    "phaseplot",
    "legend",
)


def opts_errorCheck(opts: Dict[str, Any]) -> bool:
    """Return True when an option value is illegal."""
    if opts.get("asymp") not in (1, 2, 3):
        print("vectfit: asymp must be 1, 2, or 3")
        return True
    for key in _BOOL_KEYS:
        if key not in opts or not isinstance(opts[key], bool):
            print(f"vectfit: {key} must be True or False")
            return True
    return False


def dim_errorCheck(
    F: ArrayLike,
    s: ArrayLike,
    poles: ArrayLike,
    weights: ArrayLike,
) -> bool:
    """Return True when the array shapes do not match."""
    s_arr = np.asarray(s)
    poles_arr = np.asarray(poles)
    f_arr = np.asarray(F)
    w_arr = np.asarray(weights)
    if s_arr.ndim != 1 or poles_arr.ndim != 1:
        print("vectfit: s and poles must be 1-D")
        return True
    n_samples = s_arr.size
    if f_arr.ndim == 1:
        if f_arr.size != n_samples:
            print("vectfit: F and s must have the same length")
            return True
    elif f_arr.ndim == 2:
        if f_arr.shape[1] != n_samples:
            print("vectfit: F columns must match the length of s")
            return True
    else:
        print("vectfit: F must be 1-D or 2-D")
        return True
    if w_arr.ndim == 1:
        if w_arr.size != n_samples:
            print("vectfit: weights and s must have the same length")
            return True
    elif w_arr.ndim == 2:
        n_rows = 1 if f_arr.ndim == 1 else f_arr.shape[0]
        if w_arr.shape != (n_rows, n_samples):
            print("vectfit: element weights must have shape (Nc, N)")
            return True
    else:
        print("vectfit: weights must be 1-D or 2-D")
        return True
    return False


def identifyPoles(LAMBD: ArrayLike) -> NDArray[np.uint16]:
    """Label diagonal poles as real (0) or as a conjugate pair (1 then 2)."""
    poles = np.diag(np.asarray(LAMBD))
    labels = np.zeros(poles.size, dtype=np.uint16)
    used = np.zeros(poles.size, dtype=bool)
    scale = max(1.0, float(np.max(np.abs(poles))) if poles.size else 1.0)
    tol = 1e-8 * scale
    for i, pole in enumerate(poles):
        if used[i]:
            continue
        if abs(pole.imag) <= tol:
            labels[i] = 0
            used[i] = True
            continue
        match = None
        for j in range(i + 1, poles.size):
            if used[j]:
                continue
            if abs(poles[j] - np.conj(pole)) <= tol:
                match = j
                break
        if match is None:
            labels[i] = 0 if abs(pole.imag) <= tol else 1
            used[i] = True
        else:
            labels[i] = 1
            labels[match] = 2
            used[i] = True
            used[match] = True
    return labels


def sortPoles(poles: ArrayLike) -> NDArray[np.complex128]:
    """Order real poles first by magnitude, then conjugate pairs."""
    values = np.asarray(poles, dtype=complex).reshape(-1)
    scale = max(1.0, float(np.max(np.abs(values))) if values.size else 1.0)
    tol = 1e-8 * scale
    real = [complex(p.real, 0.0) for p in values if abs(p.imag) <= tol]
    complex_poles = [complex(p) for p in values if abs(p.imag) > tol]
    real.sort(key=lambda p: abs(p))
    used = [False] * len(complex_poles)
    pairs: List[complex] = []
    for i, pole in enumerate(complex_poles):
        if used[i]:
            continue
        partner = None
        for j in range(i + 1, len(complex_poles)):
            if used[j]:
                continue
            if abs(complex_poles[j] - np.conj(pole)) <= tol:
                partner = j
                break
        first = pole if pole.imag >= 0.0 else np.conj(pole)
        pairs.append(complex(first))
        if partner is None:
            pairs.append(complex(np.conj(first)))
            used[i] = True
        else:
            pairs.append(complex(np.conj(first)))
            used[i] = True
            used[partner] = True
    pair_order = sorted(
        range(0, len(pairs), 2),
        key=lambda i: (abs(pairs[i]), -pairs[i].imag),
    )
    ordered_pairs: List[complex] = []
    for i in pair_order:
        ordered_pairs.append(pairs[i])
        ordered_pairs.append(pairs[i + 1])
    return np.asarray(real + ordered_pairs, dtype=complex)


def _pair_poles(
    poles: ArrayLike,
) -> Tuple[NDArray[np.complex128], List[str]]:
    values = np.asarray(poles, dtype=complex).reshape(-1)
    used = np.zeros(values.size, dtype=bool)
    ordered: List[complex] = []
    kinds: List[str] = []
    scale = max(1.0, float(np.max(np.abs(values))) if values.size else 1.0)
    tol = 1e-8 * scale
    for i, pole in enumerate(values):
        if used[i]:
            continue
        if abs(pole.imag) <= tol:
            ordered.append(complex(float(pole.real), 0.0))
            kinds.append("real")
            used[i] = True
            continue
        match = None
        target = np.conj(pole)
        for j in range(i + 1, values.size):
            if used[j]:
                continue
            if abs(values[j] - target) <= tol:
                match = j
                break
        if match is None:
            ordered.append(complex(pole))
            kinds.append("complex")
            used[i] = True
        else:
            first = pole if pole.imag >= 0.0 else np.conj(pole)
            ordered.append(complex(first))
            ordered.append(complex(np.conj(first)))
            kinds.append("pair")
            used[i] = True
            used[match] = True
    return np.asarray(ordered, dtype=complex), kinds


def _n_unknowns(kinds: Sequence[str]) -> int:
    count = 0
    for kind in kinds:
        count += 2 if kind in ("pair", "complex") else 1
    return count


def _basis_columns(
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
    kinds: Sequence[str],
) -> NDArray[np.complex128]:
    columns: List[NDArray[np.complex128]] = []
    index = 0
    for kind in kinds:
        pole = poles[index]
        if kind == "pair":
            columns.append(1.0 / (s - pole) + 1.0 / (s - np.conj(pole)))
            columns.append(1.0j / (s - pole) - 1.0j / (s - np.conj(pole)))
            index += 2
        elif kind == "complex":
            columns.append(1.0 / (s - pole))
            columns.append(1.0j / (s - pole))
            index += 1
        else:
            columns.append(1.0 / (s - pole))
            index += 1
    if not columns:
        return np.zeros((s.size, 0), dtype=complex)
    return np.column_stack(columns)


def _asymp_columns(s: NDArray[np.complex128], asymp: int) -> NDArray[np.complex128]:
    columns: List[NDArray[np.complex128]] = []
    if asymp >= 2:
        columns.append(np.ones(s.size, dtype=complex))
    if asymp >= 3:
        columns.append(np.asarray(s, dtype=complex))
    if not columns:
        return np.zeros((s.size, 0), dtype=complex)
    return np.column_stack(columns)


def _stack_real(
    matrix: NDArray[np.complex128],
    rhs: NDArray[np.complex128],
    weights: NDArray[np.floating],
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    weight = np.asarray(weights, dtype=float).reshape(-1, 1)
    stacked = np.vstack((matrix.real * weight, matrix.imag * weight))
    target = np.concatenate((rhs.real * weight[:, 0], rhs.imag * weight[:, 0]))
    return stacked, target


def _solve_scaled(
    matrix: NDArray[np.float64],
    rhs: NDArray[np.float64],
) -> NDArray[np.float64]:
    norms = np.linalg.norm(matrix, axis=0)
    norms = np.where(norms == 0.0, 1.0, norms)
    scaled = matrix / norms
    solution, *_ = np.linalg.lstsq(scaled, rhs, rcond=None)
    return solution / norms


def _unknowns_to_residues(
    values: NDArray[np.float64],
    kinds: Sequence[str],
) -> NDArray[np.complex128]:
    residues: List[complex] = []
    index = 0
    for kind in kinds:
        if kind == "pair":
            residues.append(values[index] + 1.0j * values[index + 1])
            residues.append(values[index] - 1.0j * values[index + 1])
            index += 2
        elif kind == "complex":
            residues.append(values[index] + 1.0j * values[index + 1])
            index += 2
        else:
            residues.append(complex(values[index]))
            index += 1
    return np.asarray(residues, dtype=complex)


def _sigma_zeros(
    poles: NDArray[np.complex128],
    residues: NDArray[np.complex128],
    d_tilde: float,
) -> NDArray[np.complex128]:
    # Zeros of σ(s) = d̃ + c (sI - A)^{-1} b are the eigenvalues of
    # A - b c / d̃, with A diagonal and b a column of ones.
    system = np.diag(poles) - np.outer(np.ones(poles.size), residues / d_tilde)
    return np.linalg.eigvals(system).astype(complex)


def _stabilize(poles: NDArray[np.complex128]) -> NDArray[np.complex128]:
    stable = np.array(poles, dtype=complex, copy=True)
    right_half = stable.real > 0.0
    stable[right_half] = -stable[right_half].real + 1.0j * stable[right_half].imag
    return stable


def _replace_zero_poles(
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
) -> NDArray[np.complex128]:
    if s.size == 0 or s[0] != 0:
        return poles
    updated = np.array(poles, dtype=complex, copy=True)
    zeros = np.flatnonzero(updated == 0)
    if zeros.size == 1:
        updated[zeros[0]] = -1.0
    elif zeros.size >= 2:
        updated[zeros[0]] = -1.0 + 10.0j
        updated[zeros[1]] = -1.0 - 10.0j
    return updated


def _as_response_matrix(F: ArrayLike) -> NDArray[np.complex128]:
    values = np.asarray(F, dtype=complex)
    if values.ndim == 1:
        return values.reshape(1, -1)
    return values


def _as_weight_matrix(
    weights: ArrayLike,
    shape: Tuple[int, int],
) -> NDArray[np.float64]:
    values = np.asarray(weights, dtype=float)
    if values.ndim == 1:
        return np.broadcast_to(values, shape).copy()
    return values


def _pole_system(
    response: NDArray[np.complex128],
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
    kinds: Sequence[str],
    weights: NDArray[np.float64],
    asymp: int,
    relax: bool,
) -> Tuple[NDArray[np.float64], NDArray[np.float64], int]:
    n_resp, n_samples = response.shape
    basis = _basis_columns(s, poles, kinds)
    extra = _asymp_columns(s, asymp)
    n_basis = basis.shape[1]
    n_elem = n_basis + extra.shape[1]
    n_sigma = n_basis + (1 if relax else 0)
    n_unknown = n_resp * n_elem + n_sigma

    rows: List[NDArray[np.float64]] = []
    targets: List[NDArray[np.float64]] = []
    for index in range(n_resp):
        block = np.zeros((n_samples, n_unknown), dtype=complex)
        start = index * n_elem
        block[:, start : start + n_basis] = basis
        if extra.shape[1]:
            block[:, start + n_basis : start + n_elem] = extra
        sigma_start = n_resp * n_elem
        block[:, sigma_start : sigma_start + n_basis] = (
            -response[index][:, None] * basis
        )
        if relax:
            block[:, -1] = -response[index]
            rhs = np.zeros(n_samples, dtype=complex)
        else:
            rhs = response[index]
        stacked, target = _stack_real(block, rhs, weights[index])
        rows.append(stacked)
        targets.append(target)

    if relax:
        extra_row = np.zeros((1, n_unknown), dtype=float)
        sigma_start = n_resp * n_elem
        extra_row[0, sigma_start : sigma_start + n_basis] = np.sum(basis, axis=0).real
        extra_row[0, -1] = float(n_samples)
        scale = float(np.sqrt(np.mean(np.abs(response) ** 2)))
        if scale == 0.0:
            scale = 1.0
        rows.append(scale * extra_row)
        targets.append(np.array([scale * n_samples], dtype=float))

    return np.vstack(rows), np.concatenate(targets), n_elem


def _fit_residues(
    response: NDArray[np.complex128],
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
    kinds: Sequence[str],
    weights: NDArray[np.float64],
    asymp: int,
) -> Tuple[NDArray[np.complex128], NDArray[np.float64], NDArray[np.float64]]:
    n_resp = response.shape[0]
    basis = _basis_columns(s, poles, kinds)
    extra = _asymp_columns(s, asymp)
    design = np.hstack((basis, extra)) if extra.size else basis
    residues = np.zeros((n_resp, poles.size), dtype=complex)
    d_term = np.zeros(n_resp, dtype=float)
    e_term = np.zeros(n_resp, dtype=float)
    n_basis = basis.shape[1]
    for index in range(n_resp):
        stacked, target = _stack_real(design, response[index], weights[index])
        solution = _solve_scaled(stacked, target)
        residues[index] = _unknowns_to_residues(solution[:n_basis], kinds)
        offset = n_basis
        if asymp >= 2:
            d_term[index] = float(solution[offset])
            offset += 1
        if asymp >= 3:
            e_term[index] = float(solution[offset])
    return residues, d_term, e_term


def _evaluate_model(
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
    residues: NDArray[np.complex128],
    d_term: NDArray[np.float64],
    e_term: NDArray[np.float64],
) -> NDArray[np.complex128]:
    fitted = np.zeros((residues.shape[0], s.size), dtype=complex)
    for index, pole in enumerate(poles):
        fitted += residues[:, index][:, None] / (s - pole)
    fitted += d_term[:, None]
    fitted += e_term[:, None] * s
    return fitted


def _relocate_poles(
    response: NDArray[np.complex128],
    s: NDArray[np.complex128],
    poles: NDArray[np.complex128],
    weights: NDArray[np.float64],
    local_opts: Dict[str, Any],
) -> NDArray[np.complex128]:
    poles, kinds = _pair_poles(poles)
    matrix, rhs, n_elem = _pole_system(
        response,
        s,
        poles,
        kinds,
        weights,
        int(local_opts["asymp"]),
        bool(local_opts["relax"]),
    )
    solution = _solve_scaled(matrix, rhs)
    n_resp = response.shape[0]
    n_basis = _n_unknowns(kinds)
    sigma_unknowns = solution[n_resp * n_elem : n_resp * n_elem + n_basis]
    if local_opts["relax"]:
        d_tilde = float(solution[-1])
        if abs(d_tilde) < 1e-12:
            matrix, rhs, n_elem = _pole_system(
                response,
                s,
                poles,
                kinds,
                weights,
                int(local_opts["asymp"]),
                False,
            )
            solution = _solve_scaled(matrix, rhs)
            sigma_unknowns = solution[n_resp * n_elem : n_resp * n_elem + n_basis]
            d_tilde = 1.0
    else:
        d_tilde = 1.0
    sigma_residues = _unknowns_to_residues(sigma_unknowns, kinds)
    relocated = _sigma_zeros(poles, sigma_residues, d_tilde)
    if local_opts["stable"]:
        relocated = _stabilize(relocated)
    relocated, _ = _pair_poles(relocated)
    return sortPoles(relocated)


def buildSER(
    Ac: ArrayLike,
    Bc: ArrayLike,
    Cc: ArrayLike,
    Dr: ArrayLike,
    Er: ArrayLike,
    complex_format: bool,
    symmetric_data: bool,
    RMO_matrixData: bool,
) -> Dict[str, Any]:
    """Pack a state-space model F(s) = C (sI - A)^{-1} B + D + s E."""
    poles = np.asarray(Ac)
    if poles.ndim == 1:
        a_mat = np.diag(poles)
    else:
        a_mat = np.array(poles, dtype=complex, copy=True)
    b_mat = np.asarray(Bc, dtype=float).reshape(-1, 1)
    c_mat = np.array(Cc, dtype=complex, copy=True)
    if c_mat.ndim == 1:
        c_mat = c_mat.reshape(1, -1)
    d_mat = np.asarray(Dr, dtype=float).reshape(-1)
    e_mat = np.asarray(Er, dtype=float).reshape(-1)
    ser: Dict[str, Any] = {
        "A": a_mat,
        "B": b_mat,
        "C": c_mat,
        "D": d_mat,
        "E": e_mat,
        "cmplx_ss": True,
        "symm_mat": bool(symmetric_data),
        "RMO_data": bool(RMO_matrixData),
    }
    if complex_format:
        return ser

    labels = identifyPoles(a_mat)
    n_poles = a_mat.shape[0]
    a_real = np.zeros((n_poles, n_poles), dtype=float)
    b_real = np.zeros((n_poles, 1), dtype=float)
    c_real = np.zeros(c_mat.shape, dtype=float)
    index = 0
    while index < n_poles:
        if labels[index] == 1 and index + 1 < n_poles:
            pole = a_mat[index, index]
            a_real[index, index] = pole.real
            a_real[index, index + 1] = pole.imag
            a_real[index + 1, index] = -pole.imag
            a_real[index + 1, index + 1] = pole.real
            b_real[index, 0] = 2.0
            b_real[index + 1, 0] = 0.0
            c_real[:, index] = c_mat[:, index].real
            c_real[:, index + 1] = c_mat[:, index].imag
            index += 2
        else:
            a_real[index, index] = float(np.real(a_mat[index, index]))
            b_real[index, 0] = 1.0
            c_real[:, index] = np.real(c_mat[:, index])
            index += 1
    ser["A"] = a_real
    ser["B"] = b_real
    ser["C"] = c_real
    ser["cmplx_ss"] = False
    return ser


def flat2full(SER: Dict[str, Any]) -> Dict[str, Any]:
    """Expand a packed vector state-space model to a square matrix model."""
    a_mat = np.asarray(SER["A"])
    b_mat = np.asarray(SER["B"])
    c_mat = np.asarray(SER["C"])
    d_mat = np.asarray(SER["D"]).reshape(-1)
    e_mat = np.asarray(SER["E"]).reshape(-1)
    n_poles = b_mat.shape[0]
    n_elem = c_mat.shape[0]
    if SER["symm_mat"]:
        n_port = int((np.sqrt(1 + 8 * n_elem) - 1) / 2)
    else:
        n_port = int(round(np.sqrt(n_elem)))
    a_full = np.zeros((n_port * n_poles, n_port * n_poles), dtype=a_mat.dtype)
    b_full = np.zeros((n_port * n_poles, n_port), dtype=float)
    c_full = np.zeros((n_port, n_port * n_poles), dtype=c_mat.dtype)
    d_full = np.zeros((n_port, n_port), dtype=float)
    e_full = np.zeros((n_port, n_port), dtype=float)

    if SER["symm_mat"]:
        packed = 0
        for col in range(n_port):
            start = col * n_poles
            stop = start + n_poles
            a_full[start:stop, start:stop] = a_mat
            b_full[start:stop, col] = np.ravel(b_mat)
            for row in range(col, n_port):
                c_full[row, col * n_poles : (col + 1) * n_poles] = c_mat[packed]
                c_full[col, row * n_poles : (row + 1) * n_poles] = c_mat[packed]
                d_full[row, col] = d_mat[packed]
                d_full[col, row] = d_mat[packed]
                e_full[row, col] = e_mat[packed]
                e_full[col, row] = e_mat[packed]
                packed += 1
        SER["symm_mat"] = False
    else:
        packed = 0
        for col in range(n_port):
            start = col * n_poles
            stop = start + n_poles
            a_full[start:stop, start:stop] = a_mat
            b_full[start:stop, col] = np.ravel(b_mat)
            if SER["RMO_data"]:
                d_full[col, :] = d_mat[col * n_port : (col + 1) * n_port]
                e_full[col, :] = e_mat[col * n_port : (col + 1) * n_port]
                for row in range(n_port):
                    c_full[col, row * n_poles : (row + 1) * n_poles] = c_mat[packed]
                    packed += 1
            else:
                d_full[:, col] = d_mat[col * n_port : (col + 1) * n_port]
                e_full[:, col] = e_mat[col * n_port : (col + 1) * n_port]
                for row in range(n_port):
                    c_full[row, col * n_poles : (col + 1) * n_poles] = c_mat[packed]
                    packed += 1

    expanded = dict(SER)
    expanded["A"] = a_full
    expanded["B"] = b_full
    expanded["C"] = c_full
    expanded["D"] = d_full
    expanded["E"] = e_full
    return expanded


def buildRES(SERC: ArrayLike, SERB: ArrayLike) -> NDArray[np.complex128]:
    """Regroup a residue matrix into shape (Ny, Ny, n)."""
    c_mat = np.asarray(SERC)
    b_mat = np.asarray(SERB)
    n_port = c_mat.shape[0]
    n_poles = int(c_mat.shape[1] / n_port)
    residues = np.zeros((n_port, n_port, n_poles), dtype=complex)
    if np.iscomplexobj(c_mat):
        packed = np.array(c_mat, dtype=complex, copy=True)
    else:
        packed = np.zeros(c_mat.shape, dtype=complex)
        b_col = np.ravel(b_mat)[:n_poles]
        pair_starts = np.flatnonzero(np.isclose(b_col, 2.0))
        for row in range(n_port):
            for col in range(n_port):
                block = np.array(
                    c_mat[row, col * n_poles : (col + 1) * n_poles],
                    dtype=complex,
                )
                for start in pair_starts:
                    real_part = block[start].real
                    imag_part = block[start + 1].real
                    block[start] = real_part + 1.0j * imag_part
                    block[start + 1] = real_part - 1.0j * imag_part
                packed[row, col * n_poles : (col + 1) * n_poles] = block
    for row in range(n_port):
        for col in range(n_port):
            residues[row, col, :] = packed[row, col * n_poles : (col + 1) * n_poles]
    return residues


def vectfitPlot(
    F: ArrayLike,
    fit: ArrayLike,
    s: ArrayLike,
    opts: Dict[str, Any],
    initialState: bool = False,
    titleLabel: str = "Vector Fitting Results",
) -> None:
    """Plot the magnitude of F and of the fit, with optional error or phase."""
    import matplotlib.pyplot as plt

    from loopkit.plots import default_rc

    response = _as_response_matrix(F)
    fitted = _as_response_matrix(fit)
    freq = np.real(np.asarray(s, dtype=complex) / (2.0j * np.pi))
    with plt.rc_context(default_rc):
        show_error = bool(opts.get("errplot")) and not initialState
        show_phase = bool(opts.get("phaseplot")) and not initialState
        n_rows = 1 + int(show_error) + int(show_phase)
        fig, axes = plt.subplots(n_rows, 1, squeeze=False)
        ax_mag = axes[0, 0]
        for index in range(response.shape[0]):
            ax_mag.plot(freq, np.abs(response[index]), linewidth=1.2)
            ax_mag.plot(
                freq,
                np.abs(fitted[index]),
                linewidth=1.3,
                linestyle="dashed",
            )
        ax_mag.set_title(titleLabel)
        ax_mag.set_ylabel("Magnitude")
        ax_mag.grid(True)
        if opts.get("legend"):
            ax_mag.legend(["samples", "fit"][: 2 if response.shape[0] == 1 else None])
        row = 1
        if show_error:
            ax_err = axes[row, 0]
            for index in range(response.shape[0]):
                denom = np.max(np.abs(response[index]))
                if denom == 0.0:
                    denom = 1.0
                rel = np.abs(response[index] - fitted[index]) / denom
                ax_err.plot(freq, np.log10(np.maximum(rel, 1e-30)), linewidth=1.2)
            ax_err.set_ylabel(r"$\log_{10}$(relative error)")
            ax_err.grid(True)
            row += 1
        if show_phase:
            ax_phase = axes[row, 0]
            for index in range(response.shape[0]):
                ax_phase.plot(freq, np.angle(response[index], deg=True), linewidth=1.2)
                ax_phase.plot(
                    freq,
                    np.angle(fitted[index], deg=True),
                    linewidth=1.3,
                    linestyle="dashed",
                )
            ax_phase.set_ylabel("Phase (deg)")
            ax_phase.grid(True)
        axes[-1, 0].set_xlabel("Frequency (Hz)")
        if opts.get("logx"):
            for axis in axes[:, 0]:
                axis.set_xscale("log")
        if opts.get("logy"):
            ax_mag.set_yscale("log")
        fig.tight_layout()
        plt.show()


def vectfit(
    F: ArrayLike,
    s: ArrayLike,
    poles: ArrayLike,
    weights: ArrayLike,
    opts: Dict[str, Any] = opts,
    graphsTitle: str = "Vector Fitting Results",
) -> Union[Tuple[Dict[str, Any], NDArray[np.complex128], float, NDArray[np.complex128]], bool]:
    """
    Relocate poles once and optionally fit residues of F(s).

    Returns ``(SER, poles, rmserr, fit)`` on success and ``False`` when
    the option or dimension checks fail.
    """
    if opts_errorCheck(opts) or dim_errorCheck(F, s, poles, weights):
        print("vectfit: not started because of an input error")
        return False

    s_arr = np.array(s, dtype=complex, copy=True).reshape(-1)
    poles_arr = np.array(poles, dtype=complex, copy=True).reshape(-1)
    response = np.array(_as_response_matrix(F), dtype=complex, copy=True)
    weights_arr = _as_weight_matrix(weights, response.shape)
    poles_arr = _replace_zero_poles(s_arr, poles_arr)

    if opts["skip_pole"]:
        poles_arr, _ = _pair_poles(poles_arr)
        poles_arr = sortPoles(poles_arr)
    else:
        poles_arr = _relocate_poles(response, s_arr, poles_arr, weights_arr, opts)
        if opts["spy1"]:
            trial_kinds = _pair_poles(poles_arr)[1]
            trial_poles, _ = _pair_poles(poles_arr)
            residues, d_term, e_term = _fit_residues(
                response,
                s_arr,
                trial_poles,
                trial_kinds,
                weights_arr,
                int(opts["asymp"]),
            )
            trial_fit = _evaluate_model(s_arr, trial_poles, residues, d_term, e_term)
            vectfitPlot(
                response,
                trial_fit,
                s_arr,
                opts,
                initialState=True,
                titleLabel=graphsTitle,
            )

    n_resp = response.shape[0]
    residues = np.zeros((n_resp, poles_arr.size), dtype=complex)
    d_term = np.zeros(n_resp, dtype=float)
    e_term = np.zeros(n_resp, dtype=float)
    fitted = np.zeros_like(response)
    rmserr = -1.0
    if not opts["skip_res"]:
        kinds = _pair_poles(poles_arr)[1]
        poles_arr, kinds = _pair_poles(poles_arr)
        residues, d_term, e_term = _fit_residues(
            response,
            s_arr,
            poles_arr,
            kinds,
            weights_arr,
            int(opts["asymp"]),
        )
        fitted = _evaluate_model(s_arr, poles_arr, residues, d_term, e_term)
        rmserr = float(
            np.sqrt(np.sum(np.abs(fitted - response) ** 2))
            / np.sqrt(response.size)
        )
        if opts["spy2"]:
            vectfitPlot(
                response,
                fitted,
                s_arr,
                opts,
                initialState=False,
                titleLabel=graphsTitle,
            )

    ser = buildSER(
        poles_arr,
        np.ones(poles_arr.size, dtype=float),
        residues,
        d_term,
        e_term,
        bool(opts["cmplx_ss"]),
        bool(opts["symm_mat"]),
        bool(opts["RMO_data"]),
    )
    return ser, poles_arr, rmserr, fitted
