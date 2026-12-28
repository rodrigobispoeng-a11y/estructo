## 28/12/2026 — MET.28r: torção na ponta da barra em I sem depender do trecho modelado

- A continuação da MET.28q passou a valer em toda ligação que prende as mesas de uma barra em I ou U: chapa de topo (também inclinada), soldada, chapas de mesa, emendas, joelho, cumeeira e base de pilar
  (`segura_o_empenamento`, em `estructo/aco/ligacao_tipos.py`). D-4375.
- **Efeito**, com a I de 200 × 100, 5 kN e Mx = 0,3 kN·m: tração no parafuso da chapa de topo no pilar de 5,0 para 14,2 %; solda da viga soldada de 4,1 para 13,2 %; solda da base de 10,4 para 19,7 %. O anterior era contra a
  segurança. Recalcular essas ligações onde algum caso tem Mx; no I de mesas diferentes, também com Vy; nas bases em U, também com Vz; e as bases com chapa de nó de contraventamento. No I de mesas iguais, sem Mx, com a carga no
  plano da alma, nada muda.
- Emendas e cumeeira adotam a torção entrando em cima da emenda, o maior bimomento (`na_emenda`): tração na emenda de topo de 3,6 para 14,4 %, contra 16,2 % da referência com 3 m de viga de cada lado.
- Testes em `tests/test_torcao_da_viga_i_met28r.py`: bimomento na seção presa contra a·T calculado à mão (Cw = Iy·h²/4) e cada ligação contra ela mesma com mais 3 m de barra na malha. O teste da base tracionada usa agora Mx = 1 kN·m, com a mesma
  conta à mão: com 5 kN·m o empenamento encosta dois cantos da placa, e a premissa dele, a placa toda fora do concreto, não vale mais.
- Revisor, 1ª rodada: reprovou a emenda e a cumeeira, que dependiam do trecho do outro lado, e a lista do que recalcular; corrigidas. 2ª rodada: aprovado.
- Chapa simples, cantoneiras, assento, viga sobre viga, T e tubo ficam como estavam.
- Pendência: a opção «Travada contra a torção» na chapa de topo e na viga U soldada muda a tela e segue à parte (MET.28r2).
