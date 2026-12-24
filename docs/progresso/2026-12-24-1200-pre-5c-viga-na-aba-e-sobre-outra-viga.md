## 24/12/2026 — PRE.5c: viga pré-moldada na aba e sobre outra viga

**O que mudou**
- A viga pré-moldada assenta na aba do T ou L invertido e no topo de outra viga. A peça vai até a alma, ou até a face de fora do topo, no comprimento, no peso, na fôrma, no 3D e no IFC. Antes era cortada
  na face da viga de apoio, e a consistência pedia um consolo que não cabia.
- A «Consistência da planta» confere a cota nos dois casos e oferece «Mover a viga», «Criar dente Gerber» e, na lateral, «Criar consolo». A correção que estragaria uma viga apoiada nesta não aparece.
- O apoio errado no pilar passou de aviso a **erro grave** (PRE-13 e PRE-14) e impede o processamento, como no TQS. O apoio em outra viga continua aviso (PRE-16).
- Aviso novo PRE-17: a aba que recebe viga ainda não é verificada.
- Em cima do pilar por onde passa uma viga mais baixa, a de cima assenta nessa viga.
- Corrigido: duas vigas em linha lançadas à parte no topo do mesmo pilar se sobrepunham; e o corte junto da viga de apoio lançada pela face errava em meia largura.
- Decisões na D-2834.

**Tempo:** em 133 vigas e 254 apoios, a consistência confere em 0,05 s e ensaia as correções em 0,45 s, só na abertura da janela. Medido no contêiner.

**Testes:** `tests/test_apoio_viga_pre5c.py`, com comprimentos, cotas e pesos à mão e um sorteio de 300 plantas; `tests/test_apoio_viga_tela_pre5a.py` ganhou a tela.

**Revisão independente:** três rodadas, cada uma com achado grave, todos corrigidos e com teste. Na 1ª: a viga sobre outra era lida no pilar e o corte em linha caía fora da
face do apoio. Na 2ª: a vizinha um pouco mais alta escondia o erro grave e a viga de apoio excêntrica deixava um pedaço de peça falso. Na 3ª: a vizinha em consolo era tomada como
apoio em cima do pilar; a correção é a que o revisor propôs e ensaiou, sem quarta rodada. Depois dela, 562 testes do item e vizinhos passaram; a suíte completa fica para o CI.

**Capturas:** `docs/capturas/pre-5c-3d.png` e `docs/capturas/pre-5c-consistencia.png`.

**Pendências**
- PRE.6: excentricidade da reação na aba. PRE.11: aba, suspensão e torção da viga que recebe outra. PRE.2: ponta da viga sobre o topo de outra no TQS.

**Aprovação visual:** o Eng. Rodrigo aprovou em 24/12/2026 (05h01 UTC) as duas capturas.
