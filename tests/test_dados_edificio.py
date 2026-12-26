"""Dados do edifício (07/11/2026): uso, norma, fundação, modelo IV/VI, materiais e cobrimentos por
edifício, critérios próprios, templates, corte esquemático e auditoria."""
import pytest

from estructo import criterios as cr
from estructo.auditoria import auditar, e_carga_de_garagem
from estructo.cargas.biblioteca import OrigemCarga
from estructo.modelo import (
    AVISO, ERRO, Corpo, Criterio, Edificio, Junta, Obra, Pavimento, Projeto, RegiaoDurabilidade,
    adicionar_edificio, duplicar_edificio, edificio_padrao, uso_da_lista, validar,
)
from estructo.modelo import template_edificio as tpl
from estructo.normas import durabilidade_6118 as dur

DO_EDIFICIO = [d for d in cr.CATALOGO if "edifício" in d.escopos]


def _torre() -> Edificio:
    return Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
        Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])


def _projeto() -> Projeto:
    return Projeto(obra=Obra("Obra", autores=["A"]))


# --- critérios próprios -------------------------------------------------------------------
def test_edificio_novo_ganha_copia_dos_criterios_do_padrao():
    p = _projeto()
    p.criterios.append(Criterio("gama_f", 1.5, "escritório"))      # escritório mudou γf
    e = adicionar_edificio(p, _torre(), "07/11/2026")
    proprios = {c.chave: c for c in p.criterios if c.escopo == "edifício" and c.alvo == e.id}
    assert set(proprios) == {d.chave for d in DO_EDIFICIO}
    assert proprios["gama_f"].valor == 1.5                       # do escritório
    assert proprios["gama_c"].valor == 1.4                       # padrão da norma (tabela 12.1)
    assert proprios["gama_f"].autor == "cópia do escritório" and proprios["gama_c"].autor == "cópia do padrão"
    # mudar o escritório depois não muda o edifício
    next(c for c in p.criterios if c.escopo == "escritório").valor = 1.6
    v = cr.valor_efetivo("gama_f", p.criterios, p.norma, edificio=e.id)
    assert v.valor == 1.5 and v.escopo == "edifício"
    assert not [x for x in validar(p) if x.severidade == ERRO and x.caminho.startswith("criterios")]


def test_edificio_novo_herda_norma_durabilidade_e_concreto_do_projeto():
    from estructo.modelo import Material
    p = _projeto()
    p.norma = "NBR 6118:2014 (só validação)"
    p.regioes = [RegiaoDurabilidade(caa="III", controle_rigoroso=True)]
    p.materiais = [Material("C40", "concreto", 40.0)]
    e = edificio_padrao(p, "Torre")
    assert (e.norma, e.caa, e.controle_rigoroso) == ("NBR 6118:2014 (só validação)", "III", True)
    assert e.fck == e.fck_pilares == e.fck_fundacoes == 40.0


def test_edificio_sempre_tem_pavimento_fundacao():
    """Pedido de 08/11/2026: não existe edifício sem o pavimento Fundação."""
    from estructo.modelo import garantir_fundacao, problemas_fundacao
    e = edificio_padrao(_projeto(), "Torre")
    # pé-direito até o pavimento de baixo (26/11/2026): a fundação não tem pavimento abaixo, zero
    assert [(p.nome, p.tipo, p.cota, p.pe_direito) for p in e.pavimentos] == [("Fundação", "Fundação", -1.0, 0.0)]
    assert problemas_fundacao(e) == []
    t = _torre()                                    # edifício antigo, sem Fundação
    assert problemas_fundacao(t) == ["O edifício precisa de um pavimento Fundação."]
    garantir_fundacao(t)
    funda = min(t.pavimentos, key=lambda p: p.cota)
    assert (funda.tipo, funda.cota, funda.pe_direito) == ("Fundação", -1.0, 0.0)
    assert next(p for p in t.pavimentos if p.tipo == "Térreo").pe_direito == 1.0   # o térreo fica a 1,00 da fundação
    assert problemas_fundacao(t) == []
    garantir_fundacao(t)                            # não duplica
    assert sum(p.tipo == "Fundação" for p in t.pavimentos) == 1
    t.pavimentos.append(Pavimento("Outra", -5.0, 1.0, "Fundação"))
    assert problemas_fundacao(t) == ["Só pode haver um pavimento Fundação."]
    t.pavimentos.pop()
    t.pavimentos.append(Pavimento("Poço", -3.0, 2.0, "Subsolo"))
    assert problemas_fundacao(t) == ["O pavimento Fundação deve ser o mais baixo do edifício."]


def test_tipos_de_pavimento_novos():
    from estructo.modelo import TIPOS_PAVIMENTO
    for tipo in ("Primeiro", "Mezanino", "Barrilete", "Garagem", "Subsolo", "Penthouse", "Casa de Máquinas",
                 "Reservatório"):
        assert tipo in TIPOS_PAVIMENTO
    e = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", -7.0, 1.0, "Fundação"),
                                                 Pavimento("G1", -6.0, 3.0, "Subsolo"), Pavimento("G2", -3.0, 3.0, "Garagem"),
                                                 Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("1º", 3.0, 3.0, "Primeiro")])
    assert not [x for x in validar(Projeto(obra=Obra("O", autores=["A"]), edificios=[e])) if "tipo desconhecido" in x.mensagem]


def test_duplicar_edificio_com_criterios_independentes():
    p = _projeto()
    e = _torre()
    e.corpos = [Corpo("A"), Corpo("B")]
    e.juntas = [Junta("J1", e.corpos[0].id, e.corpos[1].id, 0.03)]
    adicionar_edificio(p, e)
    p.criterios.append(Criterio("inercia_vigas", 0.35, "pavimento", e.pavimentos[1].id))
    copia = duplicar_edificio(p, e, "Torre B")
    assert copia.id != e.id and not {x.id for x in copia.pavimentos} & {x.id for x in e.pavimentos}
    assert {copia.juntas[0].corpo_a, copia.juntas[0].corpo_b} == {c.id for c in copia.corpos}
    gama = [c for c in p.criterios if c.chave == "gama_c" and c.escopo == "edifício"]
    assert {c.alvo for c in gama} == {e.id, copia.id}
    next(c for c in gama if c.alvo == copia.id).valor = 1.5     # muda só a cópia
    assert cr.valor_efetivo("gama_c", p.criterios, p.norma, edificio=e.id).valor == 1.4
    assert cr.valor_efetivo("inercia_vigas", p.criterios, p.norma, edificio=copia.id,
                            pavimento=copia.pavimentos[1].id).valor == 0.35
    assert not [x for x in validar(p) if x.severidade == ERRO and not x.caminho.startswith("obra")]


# --- validação dos parâmetros do edifício -------------------------------------------------
def test_validacao_de_uso_fck_e_cobrimentos():
    p = _projeto()
    e = adicionar_edificio(p, _torre())

    def msgs(sev):
        return [x for x in validar(p) if x.severidade == sev and x.caminho.startswith("edificios[0]")]
    assert not msgs(ERRO)
    e.uso = "residencial de luxo"
    assert any(x.caminho == "edificios[0].uso" for x in msgs(ERRO))
    e.uso = "Residencial"
    e.norma = "NBR 6118:2014 (só validação)"
    e.pavimentos[1].fck = 52.0                    # perfil 2014, entre C50 e C55: sem expressão (D-03)
    assert any(x.caminho == "edificios[0].pavimentos[1].fck" for x in msgs(ERRO))
    e.pavimentos[1].fck = None
    e.caa = "III"                                  # tabela 7.1: CAA III exige C30 em CA
    e.fck = 25.0
    assert any(x.caminho == "edificios[0].fck" for x in msgs(AVISO))
    e.fck = 30.0
    e.cobrimentos_usuario = {"laje": 30.0}
    assert any("justificativa" in x.caminho for x in msgs(ERRO))
    e.justificativa_cobrimento = "Exigência do cliente"
    assert not msgs(ERRO)


def test_fck_por_planta():
    e = _torre()
    e.fck, e.fck_pilares = 30.0, 40.0
    tipo = e.pavimentos[1]
    assert e.fck_do_pavimento(tipo) == 30.0 and e.fck_do_pavimento(tipo, pilares=True) == 40.0
    tipo.fck_pilares = 35.0
    assert e.fck_do_pavimento(tipo, pilares=True) == 35.0 and e.fck_do_pavimento(e.pavimentos[0], True) == 40.0


def test_cobrimento_em_contato_com_a_agua():
    # oráculo: NBR 6118 tabela 7.2, nota c (reservatórios: cobrimentos da CAA IV), linha viga/pilar:
    # CA 50 mm, CP 55 mm (Δc = 10 mm); no perfil 2014 o controle rigoroso tira 5 mm (7.4.7.4).
    # Vale qualquer que seja a CAA do edifício (D-12).
    n = "NBR 6118:2014 (só validação)"
    assert dur.cobrimento_nominal("I", dur.ELEMENTO_AGUA, n).valor == 50.0
    assert dur.cobrimento_nominal("II", dur.ELEMENTO_AGUA, n, protendido=True).valor == 55.0
    assert dur.cobrimento_nominal("II", dur.ELEMENTO_AGUA, n, controle_rigoroso=True).valor == 45.0
    assert "D-12" in dur.cobrimento_nominal("II", dur.ELEMENTO_AGUA, n).origem
    # contato com o solo (tabela 7.2) já existia: CAA II = 30 mm
    assert dur.cobrimento_nominal("II", "em contato com o solo", n).valor == 30.0


def test_uso_em_texto_livre_vira_item_da_lista():
    assert uso_da_lista("residencial") == "Residencial"
    assert uso_da_lista("Garagem") == "Garagem e estacionamento"
    assert uso_da_lista("qualquer coisa") == ""
    assert uso_da_lista("") == ""


# --- auditoria ----------------------------------------------------------------------------
def _garagem():
    return OrigemCarga("NBR6120.txt", "Tabela D - Uso", "Garagens e estacionamentos", "Veículos até 30 kN", 3.0, "kN/m²")


def _dormitorio():
    return OrigemCarga("NBR6120.txt", "Tabela D - Uso", "Edifícios residenciais", "Dormitórios", 1.5, "kN/m²")


def test_auditoria_uso_e_cargas_de_garagem():
    p = _projeto()
    e = adicionar_edificio(p, _torre())
    assert e_carga_de_garagem(_garagem()) and not e_carga_de_garagem(_dormitorio())
    avisos = auditar(p, {e.id: [_dormitorio(), _garagem()]}, vento_declarado={e.id})
    assert [a.caminho for a in avisos] == ["auditoria.edificios[0].cargas"]
    assert all(a.severidade == AVISO for a in avisos) and "residencial" in avisos[0].mensagem
    e.uso = "Misto (residencial e comercial)"
    assert auditar(p, {e.id: [_garagem()]}, vento_declarado={e.id}) == []
    e.uso = ""
    assert [a.caminho for a in auditar(p, vento_declarado={e.id})] == ["auditoria.edificios[0].uso"]


def test_auditoria_multiplos_pavimentos_sem_vento():
    p = _projeto()
    e = adicionar_edificio(p, _torre())
    assert [a.caminho for a in auditar(p)] == ["auditoria.edificios[0].vento"]
    assert auditar(p, vento_declarado={e.id}) == []
    # um pavimento só (a fundação não conta): sem aviso
    terreo = adicionar_edificio(p, Edificio("Casa", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo")]))
    assert not [a for a in auditar(p, vento_declarado={e.id}) if terreo.nome in a.mensagem]


# --- templates ----------------------------------------------------------------------------
def test_template_salva_e_cria_edificio_novo(tmp_path):
    p = _projeto()
    e = _torre()
    e.fundacao, e.modelo_estrutural, e.caa, e.fck_pilares = "Sapatas", "VI", "III", 40.0
    e.corpos = [Corpo("A"), Corpo("B")]
    e.juntas = [Junta("J1", e.corpos[0].id, e.corpos[1].id, 0.03)]
    adicionar_edificio(p, e)
    next(c for c in p.criterios if c.chave == "gama_z_nos_fixos" and c.alvo == e.id).valor = 1.05
    arquivo = tpl.salvar(tpl.do_projeto(p, e), tmp_path / "residencial" ".estedf")
    lido = tpl.ler(arquivo)
    novo = tpl.novo_edificio(lido, "Torre 2")
    assert (novo.nome, novo.fundacao, novo.modelo_estrutural, novo.caa, novo.fck_pilares) == \
        ("Torre 2", "Sapatas", "VI", "III", 40.0)
    assert novo.id != e.id and [x.nome for x in novo.pavimentos] == [x.nome for x in e.pavimentos]
    assert not {x.id for x in novo.pavimentos} & {x.id for x in e.pavimentos}
    assert {novo.juntas[0].corpo_a, novo.juntas[0].corpo_b} == {c.id for c in novo.corpos}
    adicionar_edificio(p, novo)
    tpl.aplicar_criterios(p, novo, lido.criterios)
    assert cr.valor_efetivo("gama_z_nos_fixos", p.criterios, p.norma, edificio=novo.id).valor == 1.05
    assert not [x for x in validar(p) if x.severidade == ERRO]


def test_template_invalido(tmp_path):
    ruim = tmp_path / "x.estedf"
    ruim.write_text('{"formato": "outro"}', encoding="utf-8")
    with pytest.raises(tpl.TemplateInvalido):
        tpl.ler(ruim)


# --- interface ----------------------------------------------------------------------------
from estructo_ui.corte_esquematico import geometria  # noqa: E402
from estructo_ui.janelas.edificio import AdicionarEdificio, JanelaEdificio  # noqa: E402


def test_corte_esquematico_hachura_o_pavimento_em_edicao_e_desenha_a_fundacao():
    e = _torre()
    tipo = e.pavimentos[1]
    g = geometria(e, 320, 600, tipo.id)
    # 09/11/2026: cada ocorrência do tipo aparece como "Pavimento N", com N na sequência 0, 1, 2...
    tipos = {p.id: p.tipo for p in e.pavimentos}
    assert [a.nome for a in g.andares] == [f"Pavimento {k}" if tipos[i.pavimento_id] == "Tipo" else i.nome
                                           for k, i in enumerate(e.instancias())]       # 10 andares
    # 26/11/2026: hachurada a faixa do pé-direito de cada repetição, logo abaixo da laje dela
    assert [a.numero for a in g.andares if a.destacado] == list(range(0, 8))         # as 8 repetições
    ys = [a.retangulo.top() for a in g.andares]
    assert ys == sorted(ys, reverse=True)                                            # de baixo para cima
    assert g.pecas == []                                       # padrão "Não definido": sem desenho (09/11/2026)
    e.fundacao = "Blocos sobre estacas"
    assert {p.tipo for p in geometria(e, 320, 600, None).pecas} == {"bloco", "estaca"}
    e.fundacao = "Sapatas"
    assert {p.tipo for p in geometria(e, 320, 600, None).pecas} == {"sapata"}
    e.fundacao = "Radier"
    radier = geometria(e, 320, 600, None)
    assert [p.tipo for p in radier.pecas] == ["radier"]
    assert radier.pecas[0].retangulo.width() == pytest.approx(radier.base.width())   # sob toda a base
    # como no corte do TQS (26/11/2026 22h35): a faixa acima de cada nível vai até o de cima, proporcional
    c = [i.cota for i in e.instancias()]
    faixa1, faixa2 = g.andares[1].retangulo.height(), g.andares[2].retangulo.height()
    assert faixa2 / faixa1 == pytest.approx((c[3] - c[2]) / (c[2] - c[1]))
    assert all(a.retangulo.bottom() == pytest.approx(g.niveis[k].y) for k, a in enumerate(g.andares))
    assert g.andares[1].retangulo.bottom() == pytest.approx(g.andares[0].retangulo.top())


def test_corte_esquematico_segue_o_modelo_dxf():
    """COR-01: topo (ático e cobertura) reduzido ao vão central, base da fundação mais larga que o
    edifício, terreno no nível do térreo e um nível por piso (modelo DXF do Eng. Rodrigo)."""
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Topo fundação", -0.6, 1.0, "Fundação"), Pavimento("Térreo", 0.4, 3.11, "Térreo"),
        Pavimento("Lazer", 3.51, 3.42, "Outro"), Pavimento("Tipo", 6.93, 3.06, "Tipo", repeticoes=16),
        Pavimento("Rooftop", 55.89, 3.26, "Ático"), Pavimento("Reserva", 59.15, 2.7, "Ático"),
        Pavimento("Cobertura", 61.85, 3.0, "Cobertura")])
    g = geometria(e, 520, 900, None)
    formas = [a.forma for a in g.andares]
    # 09/11/2026: o térreo é mais largo que o tipo; o ático fica reduzido
    # 26/11/2026 (corte do TQS): a forma é a da faixa ACIMA de cada nível, pelo tipo do pavimento de cima (o
    # pé-direito dele, 22h46): larga só no térreo e abaixo e no sobressolo; reduzida no ático, barrilete, reservatório
    # e cobertura; o nível mais alto é só a linha
    assert formas == ["fundacao", "normal", "normal"] + ["normal"] * 15 + ["reduzido"] * 3 + ["cobertura"]
    assert [a.numero for a in g.andares] == list(range(22))
    base, terreo = g.andares[0].retangulo, g.andares[1].retangulo
    tipo, atico, cobertura = g.andares[5].retangulo, g.andares[19].retangulo, g.andares[21].retangulo
    # 27/11/2026 00h47: a base no mesmo alinhamento dos pavimentos acima (sem o avanço)
    assert base.left() == pytest.approx(terreo.left()) and base.right() == pytest.approx(terreo.right())
    assert terreo.width() == pytest.approx(tipo.width()) and terreo.center().x() == pytest.approx(tipo.center().x())
    # topo reduzido ao vão central: metade da largura do edifício (900 a 1800 de 450 a 2250 no DXF)
    assert atico.width() == pytest.approx(tipo.width() / 2) and atico.center().x() == pytest.approx(tipo.center().x())
    assert cobertura.width() == pytest.approx(atico.width()) and cobertura.height() == 0   # só a linha do topo
    # 26/11/2026: o terreno fica no nível do térreo; o nível mais alto é o da cobertura
    assert g.y_terreno == pytest.approx(terreo.bottom()) and g.terreno.right() <= base.left() + 1e-6
    assert len(g.niveis) == 22 and g.niveis[-1].cota == pytest.approx(61.85)
    # a base é a faixa entre a fundação (a linha mais baixa) e o térreo
    assert base.bottom() == pytest.approx(g.niveis[0].y) and base.top() == pytest.approx(terreo.bottom())
    assert len(g.andares[5].pilares) == 4 and len(g.andares[19].pilares) == 2 and len(g.andares[0].pilares) == 4
    assert len(g.andares[1].pilares) == 4              # 22h46: acima do térreo (lazer), a largura do tipo
    # nome da planta só na primeira ocorrência
    assert [a.planta for a in g.andares[3:6]] == ["Tipo", "", ""]
    # sem pavimento Fundação: a base continua desenhada sob o piso mais baixo, no mesmo alinhamento
    g2 = geometria(_torre(), 320, 600, None)
    assert g2.base is not None and g2.base.width() == pytest.approx(g2.andares[0].retangulo.width())
    # o nível mais alto, só a linha, com a largura da faixa de baixo
    assert g2.andares[-1].forma == "cobertura"
    assert g2.andares[-1].retangulo.width() == pytest.approx(g2.andares[-2].retangulo.width())


def _dentro(g, largura, altura):
    caixas = [a.retangulo for a in g.andares] + [p.retangulo for p in g.pecas] + [g.base, g.terreno]
    for r in caixas:
        assert -1e-6 <= r.left() and r.right() <= largura + 1e-6, r
        assert -1e-6 <= r.top() and r.bottom() <= altura + 1e-6, r
    for nv in g.niveis:
        assert 0 <= nv.y <= altura


@pytest.mark.parametrize("largura, altura", [(330, 700), (330, 250), (600, 300), (300, 1200)])
def test_corte_esquematico_sem_distorcao_e_dentro_da_area(largura, altura):
    """Pedido de 08/11/2026: o corte se ajusta sozinho à área, sem distorção vertical. Um metro na
    vertical vale o mesmo que um metro na horizontal (o esquema tem 18 m de largura: 450 a 2250 no
    modelo DXF, em cm), e nada sai da área do desenho."""
    e = _torre()
    g = geometria(e, largura, altura, None)
    tipo = g.andares[1]
    # largura do andar normal = 1800 cm de desenho = 18 m; altura = pé-direito do Tipo
    assert tipo.retangulo.height() / tipo.retangulo.width() == pytest.approx(
        (g.andares[2].cota - tipo.cota) / 18.0, rel=1e-6)
    _dentro(g, largura, altura)
    # centrado na horizontal quando a altura é que limita
    # limites horizontais do desenho (modelo DXF; os valores mudaram em 27/11/2026 com os espaços menores)
    from estructo_ui.corte_esquematico import X_MAX, X_MIN_COM_NOMES, X_MIN_SEM_NOMES
    x_min = X_MIN_COM_NOMES if g.com_nomes else X_MIN_SEM_NOMES
    assert g.x(x_min) == pytest.approx(largura - g.x(X_MAX), abs=1e-6)


def test_corte_esquematico_com_repeticoes_sobrepostas_fica_na_tela():
    """Caso da captura de 08/11/2026: Pavimento 3 e 4 com 5 repetições cada invadem os de cima. O corte
    mostra o que foi digitado (a pendência aparece na janela), mas tudo dentro da área e de baixo para cima."""
    e = Edificio("Edifício", "Residencial", pavimentos=[
        Pavimento("Pavimento 1", 0.0, 3.0, "Fundação"), Pavimento("Pavimento 2", 3.0, 3.0, "Tipo"),
        Pavimento("Pavimento 3", 6.0, 3.0, "Tipo", repeticoes=5), Pavimento("Pavimento 4", 9.0, 3.0, "Tipo", repeticoes=5),
        Pavimento("Pavimento 5", 12.0, 3.0, "Cobertura")])
    g = geometria(e, 330, 700, None)
    _dentro(g, 330, 700)
    cotas = [a.cota for a in g.andares]
    assert cotas == sorted(cotas)
    assert max(nv.cota for nv in g.niveis) == pytest.approx(21.0)      # o Pavimento 4 5 fica em 9 + 4 × 3 = 21 m


def test_corte_esquematico_ignora_linha_sem_cota_e_aceita_cota_inteira(qtbot):
    """Linha ainda sem cota (NaN) não quebra o desenho; cota inteira vinda do código vira número na tabela."""
    e = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", -1, 1, "Fundação"),
                                                 Pavimento("Térreo", 0, 3, "Térreo"), Pavimento("Tipo", float("nan"), 3.0, "Tipo")])
    g = geometria(e, 330, 700, None)
    assert [a.nome for a in g.andares] == ["Fundação", "Térreo"]
    j = JanelaEdificio(e, projeto=_projeto())
    qtbot.addWidget(j)
    assert sorted(p.cota for p in j.edificio().pavimentos if p.nome != "Tipo") == [-1.0, 0.0]


def test_corte_esquematico_tipos_novos_no_topo_ficam_reduzidos():
    e = Edificio("E", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Mezanino", 3.0, 2.5, "Mezanino"), Pavimento("Tipo", 5.5, 3.0, "Tipo", repeticoes=3),
        Pavimento("Penthouse", 14.5, 3.0, "Penthouse"), Pavimento("Barrilete", 17.5, 2.0, "Barrilete"),
        Pavimento("Casa de máquinas", 19.5, 2.5, "Casa de Máquinas"), Pavimento("Caixa", 22.0, 2.0, "Reservatório"),
        Pavimento("Cobertura", 24.0, 1.0, "Cobertura")])
    formas = [a.forma for a in geometria(e, 330, 700, None).andares]
    # 09/11/2026: só ático, barrilete e reservatório reduzem; térreo, garagem e subsolo alargam
    # 26/11/2026 22h46: a faixa é do pavimento de cima; reduzida no ático, barrilete, reservatório e cobertura;
    # 27/11/2026 00h08: e na casa de máquinas
    assert formas == (["fundacao", "normal", "normal"] + ["normal"] * 3
                      + ["reduzido", "reduzido", "reduzido", "reduzido", "cobertura"])
    # 21/11/2026: a cobertura do topo é um andar como os outros (a regra da «só laje final» foi eliminada)


def test_janela_cria_fundacao_e_nao_deixa_remover(qtbot):
    j = JanelaEdificio(_torre(), projeto=_projeto())
    qtbot.addWidget(j)
    tipos = [l["tipo"] for l in j.tabela.modelo.linhas]
    assert tipos[-1] == "Fundação" and tipos.count("Fundação") == 1          # a última linha é a mais baixa
    assert j.barra.botao_aplicar.isEnabled()                                 # a Fundação nova conta como alteração
    j.tabela.selectRow(len(tipos) - 1)
    assert not j.botao_remover.isEnabled()
    j.tabela.selectRow(0)
    assert j.botao_remover.isEnabled()
    # trocar o tipo da Fundação segura o OK, com a pendência
    modelo = j.tabela.modelo
    modelo.setData(modelo.index(len(tipos) - 1, 1), "Subsolo")
    assert "precisa de um pavimento Fundação" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_monta_o_edificio_com_todos_os_parametros(qtbot):
    from estructo.modelo import garantir_fundacao
    p = _projeto()
    e = adicionar_edificio(p, _torre())
    garantir_fundacao(e)
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    assert [j.abas.tabText(i) for i in range(j.abas.count())] == \
        ["Gerais", "Modelo", "Pavimentos", "Materiais", "Cobrimentos", "Vento", "Empuxo", "Temperatura", "Critérios"]
    assert j.tabela_criterios.rowCount() == len(DO_EDIFICIO)
    assert not j.barra.botao_aplicar.isEnabled()
    j.uso.setCurrentText("Escritórios")
    j.norma.setCurrentText("NBR 6118:2014 (só validação)")
    j.fundacao.setCurrentText("Sapatas")
    j.botoes_modelo["VI"].setChecked(True)
    j.fcks["fck_pilares"].setCurrentIndex(j.fcks["fck_pilares"].findData(40.0))
    j.caa.setCurrentIndex(j.caa.findData("III"))
    novo = j.edificio()
    assert (novo.uso, novo.norma, novo.fundacao, novo.modelo_estrutural, novo.fck_pilares, novo.caa) == \
        ("Escritórios", "NBR 6118:2014 (só validação)", "Sapatas", "VI", 40.0, "III")
    assert j.rotulos_norma["laje"].text() == "35"            # tabela 7.2, laje, CAA III
    assert j.barra.botao_aplicar.isEnabled()
    # cobrimento do usuário sem justificativa segura o OK
    j.campos_cobrimento["laje"].editor.setText("40")
    j.campos_cobrimento["laje"].editor.textEdited.emit("40")
    assert not j.barra.botao_aplicar.isEnabled()
    j.justificativa.setText("Exigência do cliente")
    j.justificativa.textEdited.emit("Exigência do cliente")
    assert j.barra.botao_aplicar.isEnabled() and j.edificio().cobrimentos_usuario == {"laje": 40.0}
    # uso só da lista
    assert j.uso.isEditable() is False


def test_janela_salva_e_carrega_template(qtbot, tmp_path):
    p = _projeto()
    origem = _torre()
    origem.fundacao = "Sapatas"
    adicionar_edificio(p, origem)
    j = JanelaEdificio(origem, projeto=p)
    qtbot.addWidget(j)
    assert j.salvar_template(str(tmp_path / "t.estedf"))
    vazio = Edificio("Novo")
    k = JanelaEdificio(vazio, projeto=p)
    qtbot.addWidget(k)
    assert k.carregar_template(str(tmp_path / "t.estedf"))
    montado = k.edificio()
    assert montado.nome == "Novo" and montado.fundacao == "Sapatas"
    assert [x.nome for x in montado.pavimentos] == ["Fundação", "Térreo", "Tipo", "Cobertura"]   # Fundação obrigatória (08/11/2026)
    assert set(k.criterios_template) == {d.chave for d in DO_EDIFICIO}


def test_criar_edificio_com_desfazer():
    p = _projeto()
    adicionar_edificio(p, _torre())
    antes = (len(p.edificios), len(p.criterios))
    cmd = AdicionarEdificio(p, Edificio("Anexo", "Escritórios", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")]),
                            {"gama_c": 1.5})
    cmd.redo()
    anexo = p.edificios[-1]
    assert anexo.nome == "Anexo" and len(p.criterios) == antes[1] + len(DO_EDIFICIO)
    assert cr.valor_efetivo("gama_c", p.criterios, p.norma, edificio=anexo.id).valor == 1.5
    cmd.undo()
    assert (len(p.edificios), len(p.criterios)) == antes


def test_comando_novo_edificio_e_criacao_do_projeto_abrem_dados_do_edificio(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    p = _projeto()
    adicionar_edificio(p, _torre())
    janela.definir_projeto(p)
    abertas = []

    def exec_falso(self):
        abertas.append(self.windowTitle())
        self.nome.setText("Anexo")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_falso)
    janela.registro.executar("projeto.novo_edificio")
    assert abertas == ["Novo edifício — Dados do edifício"]
    assert [e.nome for e in janela.projeto.edificios] == ["Torre", "Anexo"]
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert [e.nome for e in janela.projeto.edificios] == ["Torre"]


def test_corte_esquematico_estrutura_em_cinza_sem_linhas_de_encontro(qtbot):
    """Pedidos de 07/11/2026: lajes, vigas e pilares numa só peça cinza clara, sem linha no
    encontro de pilar com laje ou viga; só os vãos e o contorno externo têm linha."""
    from PySide6.QtGui import QColor

    from estructo_ui.corte_esquematico import CorteEsquematico
    from estructo_ui.tema import CORES
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=4)])
    w = CorteEsquematico()
    qtbot.addWidget(w)
    w.resize(520, 1100)
    w.mostrar(e, None)
    imagem = w.grab().toImage()
    andar = w.geometria().andares[2]                       # um tipo com outro tipo em cima
    cinza = QColor(CORES.no_corte).name()
    for pilar in andar.pilares:
        cx = int(pilar.center().x())
        # nó, topo do pilar (encontro com a laje/viga) e meio do pilar: tudo cinza, sem linha
        for y in (andar.laje.top() - 1, andar.laje.top(), andar.laje.center().y(), andar.laje.bottom(),
                  andar.laje.bottom() + 1, pilar.center().y()):
            assert imagem.pixelColor(cx, int(round(y))).name() == cinza, (cx, y)
    vao = int((andar.pilares[0].right() + andar.pilares[1].left()) / 2)
    assert imagem.pixelColor(vao, int(andar.laje.center().y())).name() == cinza   # laje no vão
    yb = int(andar.laje.bottom())
    assert min(imagem.pixelColor(vao, y).lightness() for y in range(yb - 1, yb + 2)) < 200   # borda do vão
    assert imagem.pixelColor(vao, int(andar.retangulo.center().y())).name() == QColor(CORES.fundo_vista).name()


def test_controle_rigoroso_liberado_e_notas_da_tabela_6_1_na_janela(qtbot):
    """D-432 (21/11/2026): a caixa do Δc fica liberada no perfil 2023; notas a e b da tabela 6.1 mudam a CAA de
    projeto (II com nota a → I: viga/pilar 25 mm, C20 mínimo) e a nota b só vale para II e III."""
    from estructo_ui.janelas.edificio import JanelaEdificio
    projeto = Projeto(obra=Obra("X"))
    adicionar_edificio(projeto, Edificio("Torre"))
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)
    assert j.controle.isEnabled() and j.motivo_controle.isHidden()
    j.caa.setCurrentIndex(j.caa.findData("II"))
    j.nota_a.setChecked(True)
    assert j.caa_projeto.text().startswith("I ") and j.rotulos_norma["viga/pilar"].text() == "25"
    e = j.edificio()
    assert (e.caa, e.caa_nota_a, e.caa_projeto) == ("II", True, "I")
    j.caa.setCurrentIndex(j.caa.findData("IV"))
    assert not j.nota_b.isEnabled()


def test_usos_especiais_tip01():
    """TIP-01 (PEDIDOS-07-11-2026): a lista de uso ganha muro de arrimo/contenções e protensão de vigas isoladas."""
    from estructo.modelo import USOS_EDIFICIO, USOS_ESPECIAIS, uso_da_lista
    assert USOS_ESPECIAIS == ("Muro de arrimo / contenções", "Somente protensão de vigas isoladas")
    assert set(USOS_ESPECIAIS) <= set(USOS_EDIFICIO)
    assert uso_da_lista("muro de arrimo") == "Muro de arrimo / contenções"
    assert uso_da_lista("somente protensão") == "Somente protensão de vigas isoladas"


def test_subsolo_abaixo_do_terreno_e_sobressolo():
    """Pedidos de 21/11/2026: o subsolo fica abaixo da linha do terreno (a hachura de solo desce ao lado dele até a base,
    encostada na face do subsolo); nenhum pavimento acima do terreno fica abaixo do subsolo; tipo novo Sobressolo,
    acima do térreo, largo como ele, siglas 1SB, 2SB de baixo para cima (hipótese D-431)."""
    from estructo.modelo import problemas_ordem_pavimentos, siglas_das_ocorrencias
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -7.0, 1.0, "Fundação"), Pavimento("Subsolo 2", -6.0, 3.0, "Subsolo"),
        Pavimento("Subsolo 1", -3.0, 3.0, "Subsolo"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Sobressolo 1", 3.0, 3.0, "Sobressolo"), Pavimento("Sobressolo 2", 6.0, 3.0, "Sobressolo"),
        Pavimento("Tipo", 9.0, 2.88, "Tipo", repeticoes=2), Pavimento("Cobertura", 14.76, 3.0, "Cobertura")])
    assert problemas_ordem_pavimentos(e) == []
    assert siglas_das_ocorrencias([p.tipo for p in e.pavimentos for _ in range(p.repeticoes)]) == [
        "FUN", "2SS", "1SS", "TER", "1SB", "2SB", "01P", "02P", "COB"]
    g = geometria(e, 520, 900, None)
    # 27/11/2026 00h47: sem o avanço; subsolos, térreo e sobressolos no alinhamento do tipo
    assert [a.forma for a in g.andares][1:6] == ["normal"] * 5
    sub2, terreo = g.andares[1].retangulo, g.andares[3].retangulo
    assert g.y_terreno == pytest.approx(terreo.bottom())              # 26/11/2026: no nível do térreo
    assert g.terreno.bottom() == pytest.approx(sub2.bottom()) and g.terreno.right() == pytest.approx(sub2.left())
    # sem térreo, o terreno fica no topo do subsolo mais alto
    sem_terreo = Edificio("T", "Residencial", pavimentos=[
        Pavimento("Subsolo", -3.0, 3.0, "Subsolo"), Pavimento("Tipo", 0.0, 3.0, "Tipo")])
    g2 = geometria(sem_terreo, 520, 900, None)
    assert g2.y_terreno == pytest.approx(g2.andares[1].retangulo.bottom())
    # térreo (ou qualquer pavimento acima do terreno) abaixo do subsolo e sobressolo abaixo do térreo: erro
    invertido = Edificio("T", "Residencial", pavimentos=[
        Pavimento("Térreo", -3.0, 3.0, "Térreo"), Pavimento("Subsolo", 0.0, 3.0, "Subsolo"),
        Pavimento("Sobressolo", -6.0, 3.0, "Sobressolo")])
    mensagens = " ".join(m for _k, m in problemas_ordem_pavimentos(invertido))
    assert "abaixo do térreo" in mensagens and "sobressolo fica sempre acima do térreo" in mensagens
    so_tipo = Edificio("T", "Residencial", pavimentos=[
        Pavimento("Tipo", -3.0, 3.0, "Tipo"), Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    assert "abaixo do terreno" in problemas_ordem_pavimentos(so_tipo)[0][1]


def test_corte_esquematico_zoom_no_cursor_e_enquadrar(qtbot):
    """Pedido de 26/11/2026 22h49: a roda aproxima no ponto do cursor (o ponto sob ele fica parado), o arrasto move o
    desenho aproximado e «Enquadrar» volta ao desenho inteiro."""
    from PySide6.QtCore import QPointF

    from estructo_ui.corte_esquematico import CorteEsquematico
    w = CorteEsquematico()
    qtbot.addWidget(w)
    w.resize(520, 700)
    w.mostrar(_torre(), None)
    cursor = QPointF(300.0, 400.0)
    antes = w.no_desenho(cursor)
    w.aproximar(2.0, cursor)
    assert w.zoom == 2.0
    depois = w.no_desenho(cursor)
    assert (depois.x(), depois.y()) == pytest.approx((antes.x(), antes.y()))
    # ponto do desenho (300, 400) na tela: 2 × 300 + dx = 300 → dx = −300
    assert (w.deslocamento.x(), w.deslocamento.y()) == pytest.approx((-300.0, -400.0))
    w.aproximar(0.1, cursor)                     # não afasta além do desenho inteiro
    assert w.zoom == 1.0 and (w.deslocamento.x(), w.deslocamento.y()) == (0.0, 0.0)
    w.aproximar(3.0, cursor)
    w.botao_enquadrar.click()
    assert w.zoom == 1.0 and (w.deslocamento.x(), w.deslocamento.y()) == (0.0, 0.0)
    assert w.findChild(type(w.botao_dxf), "exportarCorteDxf") is w.botao_dxf


def test_corte_esquematico_exporta_dxf(qtbot, tmp_path):
    """Pedido de 26/11/2026 22h49: o DXF sai igual à tela, em metros, com cada linha de nível na cota dela (térreo
    0,00, tipos 3,00 a 23,16, cobertura 26,04), textos em Romans e o pé-direito girado 90°."""
    import ezdxf

    from estructo_ui.corte_esquematico import exportar_dxf
    caminho = exportar_dxf(_torre(), str(tmp_path / "corte.dxf"))
    doc = ezdxf.readfile(caminho)
    msp = doc.modelspace()
    textos = {t.dxf.text: t for t in msp.query("TEXT")}
    assert "CORTE ESQUEMÁTICO" in textos
    for nivel in ("0,00 m", "+3,00 m", "+26,04 m"):           # cota positiva com o sinal; em metros
        assert nivel in textos
    assert all(t.dxf.style == "Romans" for t in textos.values())
    # linhas horizontais de nível (camada das cotas) nas cotas 0,00, 3,00 e 26,04
    ys = sorted({round(ln.dxf.start.y, 3) for ln in msp.query("LINE[layer=='CORTE-COTAS']")
                 if abs(ln.dxf.start.y - ln.dxf.end.y) < 1e-9 and abs(ln.dxf.start.x - ln.dxf.end.x) > 1.0})
    for cota in (0.0, 3.0, 5.88, 23.16, 26.04):
        assert any(abs(y - cota) < 1e-6 for y in ys), (cota, ys)
    # pé-direito do tipo (2,88) escrito ao longo da linha de cotas, girado 90°
    assert textos["2,88"].dxf.rotation == pytest.approx(90.0)
    assert len(msp.query("HATCH")) >= 1 and len(msp.query("LWPOLYLINE")) > 10


def test_corte_esquematico_texto_em_proporcao_ao_desenho(qtbot, monkeypatch):
    """26/11/2026 23h05: o texto é do desenho, na proporção do corte do TQS (maiúsculas de 0,40 m, ~1/7 do pé-direito):
    a altura das maiúsculas é 0,40 × escala (px por metro) e o zoom da tela amplia o texto junto com o corte."""
    from PySide6.QtGui import QFont, QFontMetricsF

    import estructo_ui.corte_esquematico as ce
    g = ce.geometria(_torre(), 520.0, 700.0, None)
    for escala in (g.escala_y, 3 * g.escala_y):
        f = ce.fonte_do_desenho(QFont(), escala)
        # a métrica da fonte vem arredondada pelo rasterizador em tamanhos pequenos: tolerância de 10 %
        assert QFontMetricsF(f).capHeight() == pytest.approx(0.40 * escala, rel=0.10)
    transformacoes = []
    original = ce.desenhar

    def registrar(p, *a):
        transformacoes.append(p.transform().m11())
        original(p, *a)
    monkeypatch.setattr(ce, "desenhar", registrar)
    w = ce.CorteEsquematico()
    qtbot.addWidget(w)
    w.resize(520, 700)
    w.mostrar(_torre(), None)
    w.grab()
    w.aproximar(3.0, w.rect().center().toPointF())
    w.grab()
    assert transformacoes[0] == 1.0 and transformacoes[-1] == 3.0
