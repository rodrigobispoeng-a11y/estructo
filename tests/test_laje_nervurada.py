"""K.3d8a: laje nervurada com fôrma, capa e vazios (D-99). Oráculos à mão.

Fôrma do caso: bidirecional, altura 21 cm, intereixo 65 cm nas duas direções, vazio de 60 cm embaixo e 56 cm em cima
(nervura de 5 cm embaixo e 9 cm em cima), capa 4 cm: espessura total 25 cm. Laje de 1,30 × 1,30 m sem vigas, com
quatro vazios centrados em (0,325; 0,325), (0,975; 0,325), (0,325; 0,975) e (0,975; 0,975).

Volume de um vazio (tronco de pirâmide de bases retangulares; fórmula do prismatoide, exata para esse sólido:
V = h/6 · (A_inf + 4·A_meio + A_sup)): A_inf = 0,60² = 0,36; A_sup = 0,56² = 0,3136; A_meio = 0,58² = 0,3364;
V = 0,21/6 · (0,36 + 1,3456 + 0,3136) = 0,035 · 2,0192 = 0,070672 m³. Quatro vazios: 0,282688 m³.
Volume maciço da laje: 1,30² × 0,25 = 0,4225 m³. Concreto: 0,4225 − 0,282688 = 0,139812 m³; × 25 kN/m³ = 3,4953 kN.
Enchimento de 10 kN/m³ nos vazios: 0,282688 × 10 = 2,82688 kN, parcela própria do peso próprio.
"""
import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import ERRO, Edificio, Pavimento, Projeto, arquivo
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

CENTROS = [(0.325, 0.325), (0.975, 0.325), (0.325, 0.975), (0.975, 0.975)]


def _vazios(centros):
    return [el.VazioLaje(c) for c in centros]


def _forma():
    return FormaNervura("Cubeta 65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)


def _caso(enchimento=0.0, centros=CENTROS):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    tipo = ed.pavimentos[1]
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (1.3, 0.0), (1.3, 1.3), (0.0, 1.3)],
                   espessura=0.25, nervura=el.NervuraLaje(_forma(), 0.04, 0.0, enchimento, _vazios(centros)))
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def test_peso_proprio_desconta_os_vazios():
    proj, ed, tipo, _laje = _caso()
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(3.4953, rel=1e-12)
    (p,) = [p for p in s.parcelas if p.caso == "PP"]
    assert p.medida == pytest.approx(0.139812, rel=1e-12)
    assert s.avisos == []


def test_enchimento_dos_vazios():
    proj, ed, tipo, _laje = _caso(enchimento=10.0)
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(3.4953 + 2.82688, rel=1e-12)
    ench = [p for p in s.parcelas if p.caso == "PP" and "enchimento" in p.descricao]
    assert [(p.intensidade, p.medida) for p in ench] == [pytest.approx((10.0, 0.282688), rel=1e-12)]


def test_vazio_fora_do_contorno_nao_conta_e_avisa():
    """Quinto vazio com o centro fora da laje: não desconta (concreto 0,139812 m³) e avisa."""
    proj, ed, tipo, _laje = _caso(centros=CENTROS + [(2.0, 0.325)])
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(3.4953, rel=1e-12)
    assert any("fora do contorno" in a for a in s.avisos)


def test_nervurada_sem_vazios_fica_macica_com_aviso():
    """Sem a lista de vazios, o peso próprio continua o de maciça (hipótese conservadora, D-57): 0,4225 × 25."""
    proj, ed, tipo, laje = _caso(centros=[])
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(10.5625, rel=1e-12)
    assert len(s.avisos) == 1 and "conservadora" in s.avisos[0]


def test_validacao_da_nervura():
    proj, ed, tipo, laje = _caso()
    assert not [x for x in el.validar_laje(laje, "laje") if x.severidade == ERRO]
    laje.espessura = 0.30                         # ≠ capa + altura da fôrma (0,25)
    assert any("capa" in x.mensagem for x in el.validar_laje(laje, "laje") if x.severidade == ERRO)
    laje.espessura = 0.25
    laje.tipo = "Maciça"                          # fôrma em laje maciça
    assert any("nervura" in x.mensagem for x in el.validar_laje(laje, "laje") if x.severidade == ERRO)
    laje.tipo = "Nervurada"
    laje.nervura.forma.vazio_inferior_x = 0.70    # vazio maior que o intereixo
    assert any("vazio" in x.mensagem for x in el.validar_laje(laje, "laje") if x.severidade == ERRO)


def test_arquivo_guarda_a_nervura(tmp_path):
    proj, ed, tipo, laje = _caso(enchimento=10.0)
    caminho = arquivo.salvar(proj, tmp_path / "n.estr")
    lido = arquivo.abrir(caminho).edificios[0].pavimentos[1].lajes[0]
    assert lido.nervura == laje.nervura
    assert isinstance(lido.nervura.forma, FormaNervura) and lido.nervura.vazios[0] == el.VazioLaje((0.325, 0.325))


def test_excecao_por_ocorrencia_com_nervura_passa_pelo_arquivo(tmp_path):
    """Tipo repetido 2 vezes; na 2ª ocorrência a laje tem só 2 vazios: 0,4225 − 2 × 0,070672 = 0,281156 m³ → 7,0289 kN.
    Depois de salvar e abrir, o mesmo número (a exceção volta como NervuraLaje)."""
    from estructo.modelo import pavimento_tipo as pt
    proj, ed, tipo, laje = _caso()
    tipo.repeticoes = 2
    from estructo.modelo import comandos as cmd
    cmd.Historico(proj).executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2,
                                                       nervura=el.NervuraLaje(_forma(), 0.04, 0.0, 0.0, _vazios(CENTROS[:2]))))
    assert som.somar(proj, ed, tipo.id, 2).total("PP") == pytest.approx(7.0289, rel=1e-12)
    caminho = arquivo.salvar(proj, tmp_path / "e.estr")
    lido = arquivo.abrir(caminho)
    ed2 = lido.edificios[0]
    assert som.somar(lido, ed2, ed2.pavimentos[1].id, 2).total("PP") == pytest.approx(7.0289, rel=1e-12)
    assert som.somar(lido, ed2, ed2.pavimentos[1].id, 1).total("PP") == pytest.approx(3.4953, rel=1e-12)


def test_vazio_sobre_viga_nao_desconta_de_novo():
    """Viga 20 × 50 com eixo em x = 0 (faixa de −0,10 a 0,10): a laje perde a faixa 0 ≤ x ≤ 0,10 no recorte. Os vazios
    em x = 0,325 (base de 0,025 a 0,625) invadem a faixa da viga: não descontados. Laje recortada: 1,20 × 1,30 × 0,25
    = 0,39 m³; menos os 2 vazios de x = 0,975: 0,39 − 0,141344 = 0,248656 m³ → 6,2164 kN."""
    proj, ed, tipo, laje = _caso()
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, -0.5), (0.0, 1.8)]))
    s = som.somar(proj, ed, tipo.id)
    (p,) = [p for p in s.parcelas if p.caso == "PP" and p.nome == "L1"]
    assert p.total == pytest.approx(6.2164, rel=1e-12)
    assert any("sobre viga ou pilar" in a for a in s.avisos)


def test_vazio_cortado_pela_metade():
    """Vazio cortado com 29 cm de largura média em x (o VNERV de 29 cm do TQS junto da viga): o plano vertical passa
    pelo meio do vazio inteiro (d = 0,29 − 0,58/2 = 0), ficam 0,30 embaixo e 0,28 em cima, em y o vazio inteiro.
    V = 0,21/6 · (0,30·0,60 + 4·0,29·0,58 + 0,28·0,56) = 0,035 · (0,18 + 0,6728 + 0,1568) = 0,035336 m³, metade do
    inteiro (simetria). Laje com esse vazio só: 0,4225 − 0,035336 = 0,387164 m³ → 9,6791 kN."""
    from estructo.modelo.formas_nervura import volume_do_vazio
    assert volume_do_vazio(_forma(), 0.29, 0.0) == pytest.approx(0.035336, rel=1e-12)
    proj, ed, tipo, laje = _caso(centros=[])
    laje.nervura.vazios = [el.VazioLaje((0.30, 0.65), 0.29, 0.0)]
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(9.6791, rel=1e-12)
    laje.nervura.vazios[0].medida_x = 0.70          # maior que o vazio da fôrma
    assert any("vazios" in x.mensagem for x in el.validar_laje(laje, "laje") if x.severidade == ERRO)


def test_vazio_cortado_em_forma_retangular():
    """Fôrma retangular (D-99, `extensoes_do_vazio`): vazio_*_x = 0,60/0,56 (medido em y), vazio_*_y = 0,75/0,71
    (medido em x). Vazio inteiro: 0,21/6 · (0,75·0,60 + 4·0,73·0,58 + 0,71·0,56) = 0,035 · 2,5412 = 0,088942 m³.
    Cortado ao longo de x com 0,365 (metade de 0,73): 0,375/0,355 em x, 0,035 · (0,375·0,60 + 4·0,365·0,58 +
    0,355·0,56) = 0,035 · 1,2706 = 0,044471 m³, a metade. Cortar ao longo de y com a mesma medida seria outro sólido."""
    from estructo.modelo.formas_nervura import volume_do_vazio
    f = FormaNervura("R", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.80, 0.75, 0.71)
    assert volume_do_vazio(f) == pytest.approx(0.088942, rel=1e-12)
    assert volume_do_vazio(f, 0.365, 0.0) == pytest.approx(0.044471, rel=1e-12)


def test_capitel_valida_e_passa_pelo_arquivo(tmp_path):
    proj, ed, tipo, laje = _caso()
    laje.nervura.capiteis = [[(0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5)]]
    assert not [x for x in el.validar_laje(laje, "laje") if x.severidade == ERRO]
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr")).edificios[0].pavimentos[1].lajes[0]
    assert lido.nervura.capiteis == [[(0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5)]]
    laje.nervura.capiteis = [[(0.0, 0.0), (0.5, 0.0)]]
    assert any("capitel" in x.mensagem for x in el.validar_laje(laje, "laje") if x.severidade == ERRO)


@pytest.mark.parametrize("comprimento, angulo, corte, total", [(0.60, 0.0, 0.0, 7.6825), (0.60, 90.0, 0.0, 7.6825),
                                                                (0.60, 0.0, 0.30, 8.4025), (0.0, 0.0, 0.0, 10.5625)])
def test_unidirecional_desconta_a_peca(comprimento, angulo, corte, total):
    """VI.11e3e2: nervuras numa direção só, vazio de 0,50 embaixo e 0,46 em cima, altura 0,20, peça de 0,60 m. Prisma de
    seção trapezoidal: V = 0,20 · 0,60 · (0,50 + 0,46)/2 = 0,0576 m³. Laje de 0,4225 m³ (a do cabeçalho) com duas peças:
    0,4225 − 2 · 0,0576 = 0,3073 m³ · 25 = 7,6825 kN, a 0° ou a 90°. Uma delas cortada em 0,30 m: 0,4225 − 1,5 · 0,0576 =
    0,3361 m³ → 8,4025 kN. Sem o comprimento da peça (vazio contínuo): maciça, 10,5625 kN, com aviso."""
    proj, ed, tipo, laje = _caso(centros=CENTROS[:1] + CENTROS[3:])
    laje.nervura.forma = FormaNervura("U", "Teste", "unidirecional", 0.20, 0.65, 0.50, 0.46, comprimento=comprimento)
    laje.nervura.angulo = angulo
    laje.nervura.vazios[0].medida_x = corte
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(total, rel=1e-12)
    assert bool(s.avisos) == (comprimento == 0.0)


def test_unidirecional_nao_desconta_a_peca_que_entra_na_viga():
    """A base da peça usa o comprimento do bloco: centro em x = 0,325 e 0,60 de comprimento, vai de 0,025 a 0,625. Viga de
    b 0,20 no eixo x = 0 (face em 0,10) invade as duas peças da esquerda: descontadas só as duas da direita."""
    proj, ed, tipo, laje = _caso()
    laje.nervura.forma = FormaNervura("U", "Teste", "unidirecional", 0.20, 0.65, 0.50, 0.46, comprimento=0.60)
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 1.3)]))
    s = som.somar(proj, ed, tipo.id)
    (p,) = [p for p in s.parcelas if p.caso == "PP" and p.nome == "L1"]
    # laje fora da viga: (1,30 − 0,10) · 1,30 · 0,25 = 0,39 m³; − 2 · 0,0576 = 0,2748 m³ · 25 = 6,87 kN
    assert p.total == pytest.approx(6.87, rel=1e-9)
