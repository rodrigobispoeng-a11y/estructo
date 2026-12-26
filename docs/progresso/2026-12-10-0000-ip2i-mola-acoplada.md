## 09/12/2026 — IP.2i: rigidez acoplada da laje na base do pilar que nasce em laje (D-1377)

- `mola_laje.rigidez_no_ponto`: K 3 × 3 (UZ, RX, RY) = inversa da flexibilidade inteira no nó mestre.
- Pórtico: base em mola de coeficientes (D-183) com o material do pilar; giro da laje como K·u0.
- Critério `portico_mola_da_laje_acoplada` (padrão 1).
- Testes: K·F = I com F pelas cargas lançadas; coeficientes × Ecs = K; carga nodal = K·(0, θ0).
- OBRA-10: P302 base 1,00 → 1,33 tf·m (TQS 1,33); aço P302–P307 a 0,68–0,91 do TQS.
