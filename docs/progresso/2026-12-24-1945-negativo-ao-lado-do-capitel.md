## 24/12/2026 — Leitura do código: negativo da laje lisa ao lado do capitel (D-2900)

**O que mudou**
- O negativo sobre o pilar com capitel da laje maciça usa a altura do capitel só nas linhas que passam por dentro dele, como o TQS; ao lado e
  depois da borda, a da laje. Antes a fila inteira do pilar usava a do capitel.
- A memória de cálculo diz qual seção manda quando não é a do pico no pilar.

**Oráculos** (`tests/test_laje_lisa_capitel_por_linha_d2900.py`): flexão por metro à mão, na laje de 16 cm e no capitel de 26.

**Pendências**
- Muda a planta de armadura negativa das lajes lisas maciças com capitel: espera o ok visual do Eng. Rodrigo.
