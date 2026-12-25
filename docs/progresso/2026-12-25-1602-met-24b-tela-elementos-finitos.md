## 25/12/2026 — MET.24b: tela da barra por elementos finitos

Botão «Elementos finitos» na calculadora «Perfil metálico»: abre a barra da tela numa janela própria (`estructo_ui/janelas/perfil_elementos_finitos.py`).

- À esquerda a barra em 3D: tensões, modos de flambagem, colapso e deformação plástica em cores, com a deformada ampliada e a malha.
- À direita o modelo (onde a carga entra, o que o travamento segura, malha, imperfeições, tensão residual, perna do filete e eletrodo) e a verificação: colapso, flambagem,
  solda, comparação com a conta da norma e avisos.
- O cálculo roda em segundo plano, com o andamento e «Cancelar». Memorial em PDF com as cargas, as quatro figuras e as tabelas.
- Por padrão a carga entra na mesa de cima, a posição mais desfavorável; a conta da norma usa a meia altura.

Testes: `tests/test_perfil_elementos_finitos_janela.py` (8). Capturas: `docs/capturas/MET.24b-*.png` (roteiro `tools/bench/capturar_met24.py`).

VALIDADO por Eng. Rodrigo em 25/12/2026: tela aprovada.
