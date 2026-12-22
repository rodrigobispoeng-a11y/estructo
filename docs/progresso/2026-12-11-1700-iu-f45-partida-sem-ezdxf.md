## 11/12/2026 — IU.F45: janela principal nasce sem importar o ezdxf

Sobra do IU.F40 (fila de fluidez).

- O registro das ferramentas do editor de armaduras (`desenho.ferramentas_protensao`, importado por
  `desenho.ferramentas_documento` na montagem da aba Folha) lia `FERRAMENTAS`/`PEDIDOS` no `protensao.editor`, que
  importa `protensao.cabos` → `vigacalc.protensao_editor`/`protensao_dxf` → ezdxf (215 módulos).
- Os dois dicionários foram para `estructo/protensao/ferramentas_cabos.py` (sem ezdxf); `protensao.editor` os importa
  de lá (mesmos objetos). Nenhuma conta mudou: o editor de cabos e o DXF carregam no primeiro uso.
- Nuvem (disco quente, offscreen): criar a janela 0,85–0,90 → 0,65–0,70 s; `import ezdxf` sozinho 0,2 s aqui.
- Teste: `tests/test_partida_sem_ezdxf_iu_f45.py` (processo novo sem ezdxf e sem o editor de cabos; ferramentas
  registradas iguais, com oráculo à mão dos 12 nomes e cliques).
