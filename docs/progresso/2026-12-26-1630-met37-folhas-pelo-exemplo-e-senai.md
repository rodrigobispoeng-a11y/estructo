## 26/12/2026 — MET.37: folhas metálicas pelo projeto de exemplo e pelo manual do SENAI

Pedido do Eng. Rodrigo em 26/12/2026: usar o manual «Desenho de Estruturas Metálicas» (CBS SENAI, 1979) em todos os detalhamentos,
completando o projeto de exemplo, que continua mandando, e aprovar um elemento de cada vez. O manual vale só para a forma do desenho; medidas
mínimas e cálculo seguem as normas vigentes. Os PDFs não entram no repositório.

O que mudou:

- Toda cota: número no meio e linha de chamada até 1 mm (papel) antes do desenho, num lugar só (`cotas_metalica.FOLGA_DA_CHAMADA_MM`).
- Viga: folga das pontas, distância de eixo a eixo dos apoios, corte na altura da elevação. Aprovada.
- Pilar: níveis do topo e do pé, letra das faces e esquema de localização com o norte. Aprovado.
- Conjunto: símbolo de solda de cada chapa no corte; as que não aparecem em corte ficam com o símbolo na vista (MET.25b). Aprovado.
- Tesoura: triângulos de inclinação, vista de cima, cortes; banzos em U com as mesas para dentro e alma em duas cantoneiras em U (D-3830).
  Aprovada.
- Chapa com o meio milímetro nas cotas; chumbador em desenho de fabricação; contraventamento com a distância de PT a PT; base com a cota curta
  por fora e a arruela com o tamanho e a marca da lista (o 3D a desenhava com 99 mm, a lista trazia 80 mm). Aprovados.
- Plantas: cota entre as terças na cobertura. Aprovadas. Pedido dele depois: do contraventamento sai só o eixo, tracejado, na planta e nas
  elevações; de perto (até 1:20) segue o perfil.
- Elevações: a terça leva a marca e se apoia na tesoura vista de topo; o topo do pilar leva o nível na elevação da tesoura. Corrigido: as chapas
  soltas do cruzamento da cobertura apareciam na elevação de qualquer eixo que passasse pela origem.

Junção: ramo posto sobre o #2655 (chapas de nó menores, nó de treliça e ligações com solda).

Testes: `tests/test_folha_*_met37.py`, `tests/test_tesoura_em_u_met37.py` e outros da MET.37, com oráculo calculado à mão no próprio teste.

Pendências: ok visual das elevações e da perspectiva; terça, escada e telhas, que dependem de outros ramos (MET.37b).

Revisão independente (26/12/2026), corrigido:
- Trocar o banzo leva as duas cantoneiras em U com a largura nova; a troca de um banzo só, ou por um em que elas não cabem, é recusada. O otimizador só oferece ao banzo perfis com a mesma largura entre as mesas.
- As cantoneiras em U que não encostam nas mesas dão aviso na fabricação, e a folha deixa de dizer que estão soldadas por dentro.
- Pilar treliçado com o par em U no banzo fica sem verificação (contava como barra composta, contra a segurança; D-3830).
- «Conferir modelo»: as pontas do par no nó da tesoura não saem mais como choque. A lista de peças traz as cantoneiras uma a uma. O par em U não se curva.
- Tesoura gravada antes com a alma «Deitada»: ao ser refeita, passa aos banzos virados e ao par em U. A gravada «De pé» não muda.
- Fila: otimizar banzo e cantoneiras em U juntos; indicar a mão das cantoneiras espelhadas, se o escritório quiser.
- Segunda rodada da revisão: aprovado. Corrigidos também os menores: a troca que já tira o par não é recusada, a «Lista de perfis» só oferece ao banzo o que recebe o par, e a barra solta em par sai em duas cantoneiras na lista.
- Capturas: `docs/capturas/met37-1` a `met37-4`.
- Todos os desenhos aprovados pelo Eng. Rodrigo em 26/12/2026 (elevações 21h51 e perspectiva 22h24 UTC). Item fechado; terça, escada e telhas ficam na MET.37b.
