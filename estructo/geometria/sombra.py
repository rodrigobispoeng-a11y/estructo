"""Sombra projetada no chão para o estilo «Detalhe BIM» das vistas 3D (pedido do Eng. Rodrigo de 30/11/2026: «a sombra
com ângulo realista», como nas imagens de BIM que ele mandou). Sem Qt e sem VTK.

Sombra planar (projeção paralela pela direção do sol sobre o plano horizontal do chão): cada vértice P vai a
P' = P − t·s, com s o vetor unitário que aponta para o sol e t = (z_P − z_chão) / s_z, de modo que z_P' = z_chão
(projeção oblíqua sobre um plano; Foley, van Dam et al., «Computer Graphics: Principles and Practice», 2.ª ed., 6.1.2,
e Blinn, «Me and My (Fake) Shadow», IEEE CG&A, 1988). O sol fica no infinito: raios paralelos, sem penumbra.
Ângulos em graus: azimute a partir do +X, anti-horário visto de cima; elevação acima do horizonte.
"""
from __future__ import annotations

import math

import numpy as np

AZIMUTE_SOL = -100.0      # graus; sol a sul (−Y), um pouco a −X: na isométrica padrão a sombra cai para trás e à direita
ELEVACAO_SOL = 50.0       # graus acima do horizonte (hipótese adotada: sol de meio de manhã; só aparência)
ELEVACAO_MINIMA = 5.0     # abaixo disso a sombra fica comprida demais (sol rasante)


def direcao_sol(azimute: float = AZIMUTE_SOL, elevacao: float = ELEVACAO_SOL) -> np.ndarray:
    """Vetor unitário do chão para o sol."""
    e = math.radians(max(ELEVACAO_MINIMA, min(90.0, elevacao)))
    a = math.radians(azimute)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def projetar(vertices, sol, z_chao: float) -> np.ndarray:
    """Vértices (N×3, m) projetados no plano z = z_chao pela direção `sol` (vetor para o sol, s_z > 0)."""
    v = np.asarray(vertices, dtype=np.float64).reshape(-1, 3)
    s = np.asarray(sol, dtype=np.float64)
    s = s / np.linalg.norm(s)
    if s[2] <= 1e-9:
        raise ValueError("sol no horizonte ou abaixo: sem sombra no chão")
    t = (v[:, 2] - z_chao) / s[2]
    return v - t[:, None] * s[None, :]
