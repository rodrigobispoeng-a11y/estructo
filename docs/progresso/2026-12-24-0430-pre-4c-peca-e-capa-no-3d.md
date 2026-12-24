## 24/12/2026 — PRE.4c: a peça real, a capa e a mesa no 3D

**O que mudou**
- O 3D mostra a viga pré-moldada como ela é: seção I, T, L ou calha, dente, alma engrossada, comprimento real e folga no pilar
  (`estructo/geometria/solidos_pecas.py`). O mesmo vale nas perspectivas, no IFC, no viewer e no DXF 3D.
- Capa e mesa moldadas no local: quatro campos no grupo «Peça pré-moldada», com a figura do painel acompanhando. No 3D a capa tem cor própria e a peça desce a
  altura dela.
- A laje é recortada pela peça e pela capa, cada uma na sua altura; no T invertido entra sobre a aba.
- Mover o pilar ou a viga atualiza também as peças vizinhas.
- IFC e viewer: a peça leva o fck dos pré-moldados; a ficha do viewer separa o volume da capa.
- O aviso PRE-11 e a tarja «SEÇÃO NÃO CALCULADA» valem também para a viga com capa. Decisões na D-2789.

**Tempo:** em 90 vigas pré-moldadas com capa e 5 repetições, editar uma viga ou um pilar atualiza a cena em 50 a 60 ms (5 ms na mesma obra moldada no
local), com o recorte dos encontros incluído; na tela ele roda em segundo plano. Medido no contêiner, não no notebook.

**Revisão independente:** reprovou na primeira passada por quatro erros de geometria (a cena caía com capa em viga da largura do pilar; viga moldada no
local atravessava a peça; a viga sumia na repetição com exceção «Moldada no local»; perder o último apoio não atualizava a peça). Corrigidos, com
teste para cada um. Refeitas as 540 combinações e as edições sorteadas do revisor, saíram mais dois casos (contorno de laje que volta sobre si e laje que só
toca a folga da ponta), também corrigidos e testados.

**Testes:** `tests/test_peca_3d_pre4c.py` (volumes, níveis e recortes conferidos à mão; malha fechada; editar dá o mesmo que abrir).

**Pendências**
- O cálculo com a seção e a capa, e os cortes desenhados do edifício, são da PRE.6.
- Conferir na PRE.2 se a altura total do TQS inclui a mesa (D-2789).
- Defeito anterior a este item, também no moldado no local: apagar um pilar que só toca o canto estendido de duas vigas deixa o recorte antigo na viga
  até reabrir o 3D (`fechar_cantos` estende a viga depois da busca dos vizinhos). Precisa de item próprio.
- Nenhuma de tela: ok visual do Eng. Rodrigo em 24/12/2026 (3D e painel).
