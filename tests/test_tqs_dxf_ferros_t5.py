"""T.5/T.8 — armadura do elemento do TQS sem DWG nativo lida do DXF (`tqs.dxf_ferros`, `tqs.reserva_dxf`).

Os DXFs são montados aqui (o repositório é público e não leva arquivo do TQS), no formato das pranchas de armação
vistas no edifício de conferência e no escritório (`docs/inventario/TQS-DXF-FERROS.md`): prancha a 1:25 desenhada em
cm de papel (1 unidade do arquivo = 25 cm do objeto), chamada em TEXTs soltos «9 N1 %%c 10 C/11 C=138», barra
rebatida em polilinha com a medida de cada trecho escrita ao lado, tabela de ferros desenhada.

Oráculo à mão, a sapata S1 do Guilherme-Anna (o mesmo de `test_tqs_sapatas`: DIMSAP.LST e desenho 0001S001.DWG):
N1 9 ø10 c/11 com 22 + 94 + 22 = 138 cm (reto paralelo a x), N2 9 ø10 c/11 com 24 + 99 + 24 = 147 cm (reto paralelo
a y), as duas malhas de baixo (pernas para cima). No desenho a 1:25: 22 cm = 0,88; 94 cm = 3,76; 24 cm = 0,96;
99 cm = 3,96 unidades.
"""
from __future__ import annotations

import pytest
from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_sapatas import _edificio

from estructo.tqs import dxf_ferros as df
from estructo.tqs import reserva_dxf as rd

H = 0.25          # altura dos textos das chamadas e medidas (cm de papel)


def _textos(msp, x, y, partes, angulo=0.0, camada="TEXTARM", passo=0.6):
    """Textos soltos ao longo da linha de base (como o TQS escreve a chamada)."""
    import math
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    u = 0.0
    for p in partes:
        msp.add_text(p, dxfattribs={"layer": camada, "height": H, "rotation": angulo, "insert": (x + c * u,
                                                                                               y + s * u)})
        u += passo + 0.9 * H * len(p) * 0.5


def prancha(caminho, c_n2: int = 147, titulo_tabela: str = "S1", qtd_tabela: int = 9, n2_ligada: bool = True,
            camada_barra: str = "17"):
    """A prancha com a S1 (título em TITULOS), as duas barras rebatidas, o contorno e a tabela de ferros."""
    import ezdxf
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_text("S1", dxfattribs={"layer": "TITULOS", "height": 0.5, "insert": (0.0, 100.0)})
    msp.add_text("(ESCALA 1:25)", dxfattribs={"layer": "TEXTARM", "height": H, "insert": (0.0, 99.4)})
    # contorno da sapata (100 × 105 cm = 4,00 × 4,20) na camada de indicação: nunca é barra
    msp.add_lwpolyline([(2.0, 86.0), (6.0, 86.0), (6.0, 90.2), (2.0, 90.2)], close=True,
                       dxfattribs={"layer": "INDICACAO"})
    # N1: reto paralelo a x, pernas para cima (barra de baixo)
    msp.add_lwpolyline([(10.0, 80.88), (10.0, 80.0), (13.76, 80.0), (13.76, 80.88)],
                       dxfattribs={"layer": camada_barra})
    _textos(msp, 9.45, 80.40, ["22"])
    _textos(msp, 11.70, 80.15, ["94"])
    _textos(msp, 13.85, 80.40, ["22"])
    _textos(msp, 10.0, 79.40, ["9", "N1", "%%c 10", "C/11", "C=138"])
    # N2: reto paralelo a y, pernas para −x (do lado contrário ao «para cima» da chamada girada a 90°: barra de baixo)
    if n2_ligada:
        msp.add_lwpolyline([(20.04, 80.0), (21.0, 80.0), (21.0, 83.96), (20.04, 83.96)],
                           dxfattribs={"layer": camada_barra})
        _textos(msp, 20.40, 79.65, ["24"])
        _textos(msp, 21.30, 81.80, ["99"], angulo=90.0)
        _textos(msp, 20.40, 84.10, ["24"])
    _textos(msp, 22.0, 80.0, ["9", "N2", "%%c 10", "C/11", f"C={c_n2}"], angulo=90.0)
    # tabela de ferros desenhada
    for x, t in ((40.0, "AÇO"), (41.5, "POS"), (42.8, "BIT"), (44.0, "QUANT"), (46.0, "COMPRIMENTO")):
        _textos(msp, x, 70.0, [t])
    for x, t in ((46.0, "UNIT"), (48.0, "TOTAL")):
        _textos(msp, x, 69.5, [t])
    _textos(msp, 38.5, 69.0, [titulo_tabela])
    for k, linha in enumerate((("50A", "1", "10", str(qtd_tabela), "138", str(qtd_tabela * 138)),
                               ("50A", "2", "10", str(qtd_tabela), "147", str(qtd_tabela * 147)))):
        for x, t in zip((40.0, 41.5, 42.8, 44.0, 46.0, 48.0), linha):
            _textos(msp, x, 68.5 - 0.5 * k, [t])
    _textos(msp, 40.0, 66.5, ["RESUMO DE AÇO"])
    doc.saveas(caminho)
    return caminho


# --- leitor -----------------------------------------------------------------------------------------------------------
def test_chamada_em_textos_soltos():
    t = [df.TextoDXF(0.0 + 0.5 * k, 0.0, H, 0.0, s, "TEXTARM", k)
         for k, s in enumerate(("9", "N1", "%%c", "10", "C/11", "C=138"))]
    (ch,) = df.chamadas(t)
    assert (ch.marca, ch.quantidade, ch.bitola, ch.espacamento, ch.comprimento) == (1, 9, 10.0, 11.0, 138.0)


def test_c_na_linha_de_baixo_entra_na_chamada():
    # V133 da prancha 028: «2 N1 ø10» e, logo abaixo, «C=510»
    t = [df.TextoDXF(0.0, 0.0, H, 0.0, "2 N1 %%c10", "TEXTARM", 0),
         df.TextoDXF(0.2, -0.35, H, 0.0, "C=510", "TEXTARM", 1)]
    (ch,) = df.chamadas(t)
    assert (ch.quantidade, ch.bitola, ch.comprimento) == (2, 10.0, 510.0)


def test_nomes_do_titulo():
    assert df.nomes_do_titulo("B10=B4=B21") == ("B10", "B4", "B21")
    assert df.nomes_do_titulo("P39 Lances 1 - 5") == ("P39",)
    assert df.nomes_do_titulo("B8+B9") == ("B8", "B9")


def test_sapata_lida_do_dxf_bate_com_o_oraculo(tmp_path):
    _des, leituras, _regs = df.ler_elementos(prancha(tmp_path / "003-ARM-FUN.DXF"))
    (s1,) = leituras
    assert s1.nome == "S1" and s1.escala == pytest.approx(25.0) and s1.escala_desenho == 25
    lidas = {p.marca: (p.quantidade, p.bitola, p.espacamento, p.comprimento, p.trechos, p.reto, p.dobra_inicio,
                       p.dobra_fim, p.direcao, p.superior, p.aco, p.confianca) for p in s1.posicoes}
    assert lidas == {1: (9, 10.0, 11.0, 138.0, [22.0, 94.0, 22.0], 94.0, 22.0, 22.0, "x", False, "50A", "alta"),
                     2: (9, 10.0, 11.0, 147.0, [24.0, 99.0, 24.0], 99.0, 24.0, 24.0, "y", False, "50A", "alta")}
    assert s1.conferido and s1.barras_ligadas and s1.pendencias == []
    assert s1.camadas_barras == ("17",)                    # a camada da barra varia com a exportação (prancha 003)


def test_c_diferente_da_tabela_e_pendencia(tmp_path):
    _des, (s1,), _r = df.ler_elementos(prancha(tmp_path / "a.dxf", c_n2=150))
    n2 = next(p for p in s1.posicoes if p.marca == 2)
    # a chamada não bate com a tabela (a barra rebatida ainda liga: 24 + 99 + 24 = 147, dentro de ± 1 cm por trecho)
    assert n2.confianca == "baixa" and n2.pendencias == ["N2: C=150 na chamada × C=147 na tabela"]
    assert "N2: C=150 na chamada × C=147 na tabela" in s1.pendencias
    assert not s1.conferido and rd.dados_da_sapata(s1) is None


def test_grupo_de_iguais_multiplica_a_quantidade_da_tabela(tmp_path):
    # «S1=S12»: dois elementos iguais, a tabela soma os dois (9 × 2 = 18 barras de cada posição)
    _des, (s1,), _r = df.ler_elementos(prancha(tmp_path / "a.dxf", titulo_tabela="S1=S12", qtd_tabela=18))
    assert s1.iguais == 2 and s1.conferido


def test_barra_sem_medida_fica_media_e_nao_promove(tmp_path):
    _des, (s1,), _r = df.ler_elementos(prancha(tmp_path / "a.dxf", n2_ligada=False))
    n2 = next(p for p in s1.posicoes if p.marca == 2)
    assert n2.confianca == "média" and s1.conferido and not s1.barras_ligadas
    assert rd.dados_da_sapata(s1) is None


# --- sapata promovida a ferros ----------------------------------------------------------------------------------------
def test_sapata_conferida_vira_a_armadura_do_dwg_nativo(tmp_path):
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    prancha(tmp_path / "003-ARM-FUN.DXF")
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    avisos = rd.aplicar_na_importacao(tmp_path, e)
    assert s1.armadura_tqs["leitor"] == "dxf" and s1.desenho_tqs == {}
    assert any("S1" in a and "conferida" in a for a in avisos)
    arm = sp.detalhar(dm.dados_da_sapata(e, pav.id, s1, sp.dados_iniciais()))
    resumo = [(p.nome, p.direcao, p.quantidade, p.phi, p.espacamento, p.segmentos) for p in arm.posicoes]
    # o mesmo que o DWG nativo dá (test_tqs_sapatas.test_armadura_da_sapata_pelo_desenho_do_tqs)
    assert resumo == [("N1", "x", 9, 10.0, 11.0, [22, 94, 22]), ("N2", "y", 9, 10.0, 11.0, [24, 99, 24])]
    assert [p.comprimento for p in arm.posicoes] == [138, 147]


def test_elemento_com_dwg_nativo_nao_e_tocado(tmp_path):
    from test_tqs_sapatas import DADOS_S1
    prancha(tmp_path / "003-ARM-FUN.DXF", c_n2=150)
    e, _ = _edificio()
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    s1.armadura_tqs = DADOS_S1
    rd.aplicar_na_importacao(tmp_path, e)
    assert s1.armadura_tqs is DADOS_S1 and not s1.desenho_tqs


# --- reserva como desenho (T.8) ---------------------------------------------------------------------------------------
def _com_reserva(tmp_path):
    prancha(tmp_path / "003-ARM-FUN.DXF", c_n2=150)
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    avisos = rd.aplicar_na_importacao(tmp_path, e)
    return e, pav, s1, avisos


def test_sapata_que_nao_confere_entra_como_desenho(tmp_path):
    _e, _pav, s1, avisos = _com_reserva(tmp_path)
    assert not s1.armadura_tqs and s1.desenho_tqs["conferido"] is False
    assert s1.desenho_tqs["arquivo"] == "003-ARM-FUN.DXF (S1)" and s1.desenho_tqs["escala"] == 25
    assert s1.desenho_tqs["tabela"] == [["50A", 1, 10.0, 9, 138, 1242], ["50A", 2, 10.0, 9, 147, 1323]]
    assert any("desenho do DXF" in a and "com pendência: S1" in a for a in avisos)


def test_niveis_do_desenho_de_reserva_vao_a_folha(tmp_path):
    from estructo.desenho import documento as dd
    from estructo.desenho.folha import na_folha
    from estructo.desenho.saida_folha import categoria_do_nivel
    _e, _pav, s1, _a = _com_reserva(tmp_path)
    doc = dd.de_dict(s1.desenho_tqs["documento"])
    nomes = {n.numero: n.nome for n in doc.niveis}
    # a barra ligada (N1) vai ao nível das barras rebatidas, azul na folha; o título ao do título, com 4 mm
    assert categoria_do_nivel(nomes[df.NIVEL_BARRA]) == "ferro"
    assert categoria_do_nivel(nomes[df.NIVEL_TITULO]) == "titulos"
    (tit,) = [o.anotacao for o in doc.objetos if o.nivel == df.NIVEL_TITULO]
    assert tit.altura_texto == pytest.approx(rd.ALTURA_TITULO_MM)
    # as chamadas e o contorno (camadas TEXTARM e INDICACAO) não podem cair no nível «Notas», que sai da folha
    assert not any(n.lower().startswith("nota") for n in nomes.values())
    assert len(na_folha(doc).objetos) == len(doc.objetos)
    # a tabela de ferros da prancha não entra no desenho (vai à tabela geral pelo declarado)
    textos = {getattr(o.anotacao, "texto", "") for o in doc.objetos if o.anotacao is not None}
    assert "RESUMO DE AÇO" not in textos and "50A" not in textos


def test_desenho_de_reserva_na_escala_do_objeto(tmp_path):
    from estructo.desenho import documento as dd
    _e, _pav, s1, _a = _com_reserva(tmp_path)
    doc = dd.de_dict(s1.desenho_tqs["documento"])
    caixas = set()
    for o in doc.objetos:
        if o.nivel == df.NIVEL_BARRA:
            xs, ys = zip(*o.primitiva.pontos)
            caixas.add((round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6)))
    # em metros do objeto: N1 com 94 cm de reto em x e pernas de 22; N2 com 99 em y e pernas de 24
    assert caixas == {(0.94, 0.22), (0.24, 0.99)}


def test_detalhar_troca_o_detalhe_calculado_pela_reserva(tmp_path):
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import relacao_ferros as rf
    from estructo.modelo import Obra, Projeto
    e, pav, s1, _a = _com_reserva(tmp_path)
    proj = Projeto(obra=Obra("x"), edificios=[e])
    docs, _av = dtl.gerar(proj, e, tipos=("sapatas",))
    dos_s1 = [d for d in docs if d.nome == "S1"]
    assert len(dos_s1) == 1 and rd.e_reserva(dos_s1[0]) and dos_s1[0].pavimento_id == pav.id
    assert dos_s1[0].aplicacao["elemento_id"] == s1.id
    assert any(d.nome == "S12" and not rd.e_reserva(d) for d in docs)      # a outra segue calculada
    # o aço da folha é o declarado na tabela do DXF
    pos = rf.posicoes(dos_s1[0])
    assert [(p.marca, p.aco, p.bitola_mm, p.quantidade, p.comprimento_cm) for p in pos] == [
        (1, "50A", 10.0, 9, 138), (2, "50A", 10.0, 9, 147)]


def test_forma_alterada_marca_o_desenho_de_reserva(tmp_path):
    """Como na T.9 (D-1015): a importação grava a fôrma do elemento também no desenho do DXF; 1 cm a mais na altura
    da sapata marca o detalhe, e «Manter a armadura do TQS na fôrma nova» grava a fôrma de agora."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    from estructo.tqs import forma_importada as fi
    e, _pav, s1, _a = _com_reserva(tmp_path)
    assert fi.registrar(e) == 1 and s1.desenho_tqs[fi.CHAVE]
    e.documentos, _av = dtl.gerar(Projeto(obra=Obra("x"), edificios=[e]), e, tipos=("sapatas",))
    doc = next(d for d in e.documentos if d.nome == "S1")
    assert fi.e_importado(e, doc) and not fi.forma_mudou(e, doc)
    cm.aplicar(e, cm.alterar(e, s1.id, altura=s1.altura + 0.01))
    assert fi.forma_mudou(e, doc)
    dif, _lajes = fi.confirmar(e, [doc.id])
    cm.aplicar(e, dif)
    assert not fi.forma_mudou(e, doc)


def _dois_pavimentos():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Sapata
    a, b = Pavimento(nome="A", sapatas=[Sapata(nome="S1")]), Pavimento(nome="B", sapatas=[Sapata(nome="S1")])
    return Edificio(nome="E", pavimentos=[a, b]), a, b


def test_nome_repetido_em_dois_pavimentos_usa_o_dxf_da_planta(tmp_path):
    # a S1 (como a V1) existe nas duas plantas: o DXF da pasta da planta A é só da S1 de A
    (tmp_path / "A").mkdir()
    prancha(tmp_path / "A" / "003-ARM-FUN.DXF")
    e, a, b = _dois_pavimentos()
    rd.aplicar_na_importacao(tmp_path, e, {a.id: tmp_path / "A", b.id: tmp_path / "B"})
    assert a.sapatas[0].armadura_tqs["leitor"] == "dxf"
    assert not b.sapatas[0].armadura_tqs and not b.sapatas[0].desenho_tqs


def test_nome_repetido_sem_o_dxf_na_pasta_da_planta_nao_usa_o_dxf(tmp_path):
    prancha(tmp_path / "003-ARM-FUN.DXF")                 # na pasta do edifício: de qual planta?
    e, a, b = _dois_pavimentos()
    avisos = rd.aplicar_na_importacao(tmp_path, e, {a.id: tmp_path / "A", b.id: tmp_path / "B"})
    assert not any(s.armadura_tqs or s.desenho_tqs for s in (a.sapatas[0], b.sapatas[0]))
    assert any("se repete em mais de um pavimento" in x and "S1 (A)" in x and "S1 (B)" in x for x in avisos)


def test_reserva_troca_so_o_detalhe_do_pavimento_do_elemento(tmp_path):
    from types import SimpleNamespace
    _e0, _p0, s1, _a = _com_reserva(tmp_path)
    e, a, b = _dois_pavimentos()
    b.sapatas[0].desenho_tqs = s1.desenho_tqs                # só a S1 de B entrou pelo DXF
    calc = [SimpleNamespace(tipo="armadura_fundacao", nome="S1", pavimento_id=p.id, aplicacao={"tipo": "sapata"})
            for p in (a, b)]
    docs, avisos = rd.aplicar_reservas(e, calc, ("sapatas",))
    assert docs[0] is calc[0] and not avisos                  # a S1 de A segue com o detalhe dela
    assert len(docs) == 2 and rd.e_reserva(docs[1]) and docs[1].pavimento_id == b.id
    assert docs[1].aplicacao["tipo"] == "reserva_tqs_sapata"
    # o Detalhar só de blocos não toca a reserva da sapata
    assert rd.aplicar_reservas(e, calc, ("blocos",))[0] == calc


def test_promover_leva_a_forma_da_importacao(tmp_path):
    from estructo.modelo import comandos as cm
    from estructo.tqs import forma_importada as fi
    e, _pav, s1, _a = _com_reserva(tmp_path)
    fi.registrar(e)
    ref = s1.desenho_tqs[fi.CHAVE]
    prancha(tmp_path / "003-ARM-FUN.DXF")
    cm.aplicar(e, rd.promover(e, s1.id))
    assert s1.armadura_tqs[fi.CHAVE] == ref

def test_aco_declarado_do_grupo_dividido_pelos_iguais():
    from types import SimpleNamespace
    doc = SimpleNamespace(aplicacao={"tipo": rd.APLICACAO, "iguais": 2,
                                     "tabela": [["50A", 1, 10.0, 18, 138, 2484], ["60B", 3, 5.0, 7, 90, 630]]})
    pos = rd.posicoes_declaradas(doc, "S1")
    # 18 / 2 = 9; 7 não divide por 2: fica a quantidade da tabela (conservadora, D-1016); «60B» do TQS = 60A (D-791)
    assert [(p.marca, p.aco, p.quantidade) for p in pos] == [(1, "50A", 9), (3, "60A", 7)]


def test_central_de_avisos_lista_a_reserva(tmp_path):
    from estructo.modelo import Obra, Projeto
    e, _pav, s1, _a = _com_reserva(tmp_path)
    (av,) = rd.avisos_da_reserva(Projeto(obra=Obra("x"), edificios=[e]), e)
    assert av.codigo == rd.CODIGO_AVISO and av.elemento_id == s1.id
    assert "N2: C=150 na chamada × C=147 na tabela" in av.mensagem


def test_promover_depois_de_corrigido_o_dxf(tmp_path):
    from estructo.modelo import comandos as cm
    e, _pav, s1, _a = _com_reserva(tmp_path)
    with pytest.raises(ValueError, match="ainda não confere"):
        rd.promover(e, s1.id)
    prancha(tmp_path / "003-ARM-FUN.DXF")                  # o DXF corrigido
    dif, linhas = rd.promover_todos(e)
    assert linhas == [("S1", "promovido a ferros (armadura do TQS lida do DXF, conferida)")]
    assert not s1.armadura_tqs                              # a diferença só muda o modelo quando aplicada
    cm.aplicar(e, dif)
    assert s1.armadura_tqs["leitor"] == "dxf" and s1.desenho_tqs == {}
    cm.reverter(e, dif)                                     # desfazer devolve a reserva como desenho
    assert not s1.armadura_tqs and s1.desenho_tqs["conferido"] is False


def test_viga_fica_como_desenho_ao_promover():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Viga
    v = Viga(nome="V1", desenho_tqs={"caminho": "x.dxf", "titulo": "V1"})
    e = Edificio(nome="E", pavimentos=[Pavimento(nome="T", vigas=[v])])
    with pytest.raises(ValueError, match="ainda não converte viga"):
        rd.promover(e, v.id)


# --- interface: TQS › Promover a ferros -------------------------------------------------------------------------------


def test_botao_promover_a_ferros(janela, tmp_path):  # noqa: F811
    from estructo.modelo import Obra, Projeto
    from estructo_ui.ribbon import ABAS
    itens = {i.id: i.rotulo for a in ABAS if a.nome == "TQS" for g in a.grupos for i in g.itens}
    assert itens.get("bim.promover_tqs") == "Promover a ferros"
    e, _pav, s1, _a = _com_reserva(tmp_path)
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    janela.consultas = []
    janela.comandos_modelador.mostrar_consulta = lambda t, linhas, nota="": janela.consultas.append((linhas, nota))
    assert janela.comandos_modelador.promover_tqs() is True             # ainda não confere: fica como desenho
    assert janela.consultas[-1][0] == [("S1", "o DXF ainda não confere (N2: C=150 na chamada × C=147 na tabela)")]
    assert s1.desenho_tqs and not s1.armadura_tqs
    prancha(tmp_path / "003-ARM-FUN.DXF")
    assert janela.comandos_modelador.promover_tqs() is True
    assert s1.armadura_tqs["leitor"] == "dxf" and not s1.desenho_tqs
    assert janela.consultas[-1][1].startswith("1 de 1 elemento(s) promovido(s)")


def test_reserva_tira_tambem_o_detalhe_impossivel_do_elemento(tmp_path):
    """EO.2 (OBRA-3, P101/P103/P105): o elemento com reserva do DXF que o Estructo recusou saía duas vezes, como
    «IMPOSSÍVEL DIMENSIONAR» e como a reserva com a armadura do TQS; fica só a reserva."""
    from types import SimpleNamespace
    _e0, _p0, s1, _a = _com_reserva(tmp_path)
    e, a, b = _dois_pavimentos()
    b.sapatas[0].desenho_tqs = s1.desenho_tqs
    calc = [SimpleNamespace(tipo="armadura_fundacao", nome="S1", pavimento_id=b.id,
                            aplicacao={"tipo": "impossivel_dimensionar", "elemento": "sapata"})]
    docs, avisos = rd.aplicar_reservas(e, calc, ("sapatas",))
    assert len(docs) == 1 and rd.e_reserva(docs[0]) and not avisos
