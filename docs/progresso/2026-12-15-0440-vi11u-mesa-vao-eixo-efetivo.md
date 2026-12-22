## 15/12/2026 — VI.11u vão da mesa colaborante entre os eixos efetivos (D-2315)

- Pórtico e grelha: com o critério `portico_mesa_vao_eixo_efetivo` (padrão sim), o ℓ do «a» da mesa (14.6.2.2) vai
  entre os eixos efetivos dos apoios (14.6.2.4), como o «L» do RELGER do TQS.
- Obra-padrão: largura da mesa igual ao BCs do TQS em 87 de 98 vãos (antes 39). Placar 26: vigas, flexão 270 de 280,
  reações 232 de 268.
- Roteiro novo `tools/bench/diag_vigas_obra.py` (vigas de uma obra sem a rodada inteira; `--mesas`).
- Pendência: mesas do Piso 2 com capa fina ao lado.
