## 10/12/2026 — VI.10d6: fôrma PavPlus × tabela do fabricante

- A geometria das fôrmas nervuradas (`formas_nervura.secao_da_nervura` e `volume_do_vazio`) foi conferida contra a
  tabela de especificações das fôrmas PavPlus do manual do fabricante (Impacto, 2021, Tabela 2). Nas 6 fôrmas (h 10, 15
  e 20 cm; capa 10 e 12 cm), área da nervura, CG, maciça de mesma inércia, consumo e peso próprio batem dentro do
  arredondamento da tabela. Novo teste: `tests/test_pavplus_tabela2_vi10d6.py`, com a conta à mão da 1ª linha.
- A OBRA-4 importa do TQS a fôrma h 10 + capa 10 (intereixo 61 cm, vazio 48,5/45,5 cm) em todos os pavimentos
  protendidos, a mesma da tabela. O peso próprio da laje PavPlus não tem diferença de geometria com o TQS.
- Sem mudança de código.
