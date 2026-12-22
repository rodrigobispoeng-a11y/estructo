"""D-2339 (16/12/2026, FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2; dados só no material privado).

Na planta com laje treliçada ou nervurada a grelha do TQS sai dos critérios do NERVURA.DAT (D-2300), que não tem a
«Dist min para intersec prox a ponta de barra» do CRITGRE (5 cm, D-2308). Medido em todos os cruzamentos a até 6 cm
da face de pilar com viga dos .GRE da obra-padrão:
- Piso 2 (nervurado): sem nó só entre faixas da treliçada: P2 de borda, a faixa de borda y = 0,155 pela x = 4,90, 3 cm
  além da face y = 0,125; P11, a faixa x = 0,155 pela y = 9,90, 0,5 cm (D-2309); P1, a travamento x = 0,0875 pela
  y = 0,155, 1,2 cm. Com nó: a vigota y = 3,97 pela x = 0,0875 no P6 (3 cm, D-2334) e a MACIÇA L3: x = 7,35 pela
  y = 4,90 no P16 (2,5 cm), x = 9,80 pela y = 4,90 e 5,25 no P8 (5 cm);
- Tipo, Cobertura e Transição (só maciça): os mesmos cruzamentos da maciça sem nó (D-2308).
O nó a mais no P2 mandava a faixa ao apoio da laje no pilar (0,249 tf no peso próprio, TQS 0,090) e tirava da V6
(1,275 × 1,411); o solver do .GRE com o nó acrescentado dá 0,265 e 1,247. No P16 faltava o nó: o apoio da laje na face
oeste levava 0,102 tf (TQS 0,277) e a V5 recebia mais no P16. Critério `grelha_cruzamento_face_planta_nervurada`
(1, como o TQS; 0 = a regra da planta maciça).

Casos (oráculo pela geometria):
- o da S.5d4 (`test_grelha_trelicada_s5d4`, laje 3,00 × 2,40 com as fileiras de blocos: faixa de borda y = 0,18 de 0,10
  a 0,26, vigota y = 0,635) com as transversais da capa (x = 0,35, 0,70, …) e o P1 de canto 0,80 × 0,30: face
  y = 0,15. A transversal x = 0,35 só chega à face; a faixa y = 0,18 fica 3 cm além: sem nó em (0,35; 0,18); a vigota
  y = 0,635 guarda o nó. Com o critério desligado (só a ponta de 1 cm, D-2309) o nó (0,35; 0,18) fica;
- o da D-2308 (`test_grelha_cruzamento_face_pilar_d2308`, maciça, P5 com a V5, linha x = 1,05 a 5 cm da face) com uma
  treliçada ao lado na mesma planta: a maciça guarda os nós (1,05; 1,05) e (1,05; 1,40); desligado, a D-2308 os tira."""
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_cruzamento_face_pilar_d2308 import _p5_com_viga
from tests.test_grelha_pavimento import _gerar, _no_em
from tests.test_grelha_trelicada_s5d4 import _com_blocos


def _p1_largo(*criterios):
    proj, ed, cob, _laje = _com_blocos()
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    for lc in p1.lances:
        lc.b, lc.h = 0.80, 0.30
    proj.criterios += [Criterio("grelha_trelicada_transversais", 1.0, "edifício", ed.id)]
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return _gerar(proj, ed, cob)


def _macica_ao_lado_de_trelicada(*criterios):
    proj, ed, cob = _p5_com_viga(*criterios)
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    cob.lajes.append(el.Laje("L2", tipo="Treliçada", contorno=[(4.0, 0.0), (6.0, 0.0), (6.0, 2.5), (4.0, 2.5)],
                             espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0)))
    return _gerar(proj, ed, cob)


def test_faixa_de_borda_a_3_cm_da_face_passa_sem_no():
    s = _p1_largo()
    assert s.erros == []
    assert _no_em(s, 0.35, 0.15)                       # a transversal chega à face
    assert not _no_em(s, 0.35, 0.18)
    assert _no_em(s, 0.35, 0.635)                      # a vigota guarda o nó


def test_faixa_de_borda_com_o_criterio_desligado():
    s = _p1_largo(("grelha_cruzamento_face_planta_nervurada", 0.0))
    assert _no_em(s, 0.35, 0.18)


def test_macica_da_planta_nervurada_guarda_o_no_junto_da_face():
    s = _macica_ao_lado_de_trelicada()
    assert s.erros == []
    assert _no_em(s, 1.05, 1.05) and _no_em(s, 1.05, 1.40)


def test_macica_da_planta_nervurada_com_o_criterio_desligado():
    s = _macica_ao_lado_de_trelicada(("grelha_cruzamento_face_planta_nervurada", 0.0))
    assert not _no_em(s, 1.05, 1.05) and not _no_em(s, 1.05, 1.40)
