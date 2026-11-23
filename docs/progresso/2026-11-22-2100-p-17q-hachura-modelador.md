## 22/11/2026 — P.17q Hachura no modelador

Pedidos do Eng. Rodrigo de 20h44 a 20h49 (Cuiabá). Hipóteses em D-512.

- Causa do «não funcionava»: fora do modo fôrmas o comando só avisava no rodapé. Agora entra no modo fôrmas e segue.
- Ribbon Desenho › Chamadas: «Hachura retangular» (novo, canto oposto no cursor até o 2º clique, com prévia) e
  «Hachura por contorno» (vértices; Enter, C ou o 1º vértice fecham; prévia do contorno fechado até o cursor).
- Capturas na hachura: meio, perpendicular e mais próximo de qualquer face ou linha, além das ligadas.
- Padrões do CAD (`estructo/desenho/padroes_hachura.py`): a tela traça as linhas do acadiso.pat pelo ezdxf e o DXF grava
  o mesmo padrão com a mesma escala; janela com a amostra de cada padrão. Novos: Concreto, Areia, Madeira, Brita,
  Tijolo, Aço, Isolamento.
- Testes: `tests/test_hachura_cad.py` (oráculo do espaçamento do ANSI31 à mão), teste antigo de 11/11 ajustado ao comando
  que abre o modo fôrmas e às linhas do padrão na tela. Capturas `docs/capturas/p-17q-*.png`.
- Pendente: ok visual do Eng. Rodrigo (PR #575).
