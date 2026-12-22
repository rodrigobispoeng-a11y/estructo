## 15/12/2026 — RR.22 transferência ao pórtico com a memória dos textos do hash ampliada

Frente RR (thread «Cortar o tempo das flechas no global»).

- Contagem na transferência da OBRA-7 (sitecustomize com contadores em `contrato._texto_do_item`): 655 mil textos de
  itens refeitos contra 85 mil reaproveitados; a memória `_ITENS` (400 mil itens, pela identidade do item congelado)
  enchia e se apagava duas vezes, e as grelhas se re-hasheiam a cada passo (hiperestático, pilares em laje, mola da
  laje, transferência).
- `contrato.textos_ampliados(n)`: no bloco, `_ITENS` guarda até n; ao sair, volta ao limite e se apaga se passou.
  `transferir_edificio` usa o dobro dos itens das grelhas (barras, nós, cargas, engastamentos, vínculos).
- OBRA-7 (mesmo container, com a contagem): transferência 96,7 → 87,4 s; reaproveitados 85 mil → ~350 mil. Vigas
  e documentos do global iguais.
- Teste: `tests/test_rr21_transferencia_memorias.py::test_textos_ampliados_so_dentro_do_bloco` (limite só no bloco,
  hash igual com a memória cheia, vazia e ampliada).
- Pendências: os textos refeitos que sobram são de itens novos de cada grelha (1ª vez no processo do pórtico).
