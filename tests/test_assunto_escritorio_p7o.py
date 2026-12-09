"""P.7o: o assunto do carimbo do escritório e o título sugerido das pranchas de armação, pelas referências 005, 011 e
028 (privado/REF-PRANCHAS, fora do repositório).

Oráculo (textos do campo ASSUNTO nos DXF):
- 028: «02-TERREO» na primeira linha e «DET. ARMADURA DAS VIGAS» na segunda (folha do pavimento);
- 005: «FUNDAÇÃO» e «DET. ARMADURA DOS BLOCOS» (folha do pavimento Fundação);
- 011: «PILAR» e «DET. ARMADURA PILARES» (folha do edifício, sem pavimento).
A primeira linha é o pavimento; sem pavimento, o elemento da prancha. A segunda é o título da folha.
"""
from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas


def _assunto(titulo, conteudo, pavimento=None):
    e = Edificio("Ed", pavimentos=[Pavimento(pavimento, 0.0, 3.0)] if pavimento else [])
    f = em.Folha(titulo, conteudo, "A1", e.pavimentos[0].id if pavimento else "")
    e.folhas.append(f)
    projeto = Projeto(obra=Obra("Obra"), edificios=[e])
    c = CriteriosPranchas()
    assert c.modelo_carimbo == "Escritório"
    el = cb.desenhar(fl.papel_da_folha(f, c), cb.dados_do_carimbo(projeto, e, f, c), c)
    return [x.texto for x in el if x.tipo == "texto" and x.campo == "assunto" and x.texto != "ASSUNTO"]


def test_assunto_das_referencias():
    assert _assunto("Det. armadura das vigas", "Armação de vigas", "02-Terreo")[:2] == ["02-TERREO",
                                                                                         "DET. ARMADURA DAS VIGAS"]
    assert _assunto("Det. armadura dos blocos", "Armação de fundações", "Fundação")[:2] == [
        "FUNDAÇÃO", "DET. ARMADURA DOS BLOCOS"]
    assert _assunto("Det. armadura pilares", "Armação de pilares")[:2] == ["PILAR", "DET. ARMADURA PILARES"]


def test_titulo_em_duas_linhas_vale_como_esta():
    assert _assunto("Linha 1\nLinha 2", "Armação de vigas", "Tipo")[:2] == ["LINHA 1", "LINHA 2"]


def test_titulo_sugerido_no_modelo_do_escritorio():
    assert em.titulo_sugerido("Armação de vigas", "Térreo", [], escritorio=True) == "Det. armadura das vigas"
    assert em.titulo_sugerido("Armação de pilares", "", [], escritorio=True) == "Armadura dos pilares"
    assert em.titulo_sugerido("Formas", "Tipo", [], escritorio=True) == "Planta de fôrmas"
    # duas folhas do mesmo pavimento: a segunda numerada; de outro pavimento, o mesmo título (o pavimento vai no carimbo)
    f = em.Folha("Det. armadura das vigas", "Armação de vigas", "A1", "p1")
    assert em.titulo_sugerido("Armação de vigas", "Térreo", [f], escritorio=True, pavimento_id="p1") == \
        "Det. armadura das vigas (2)"
    assert em.titulo_sugerido("Armação de vigas", "Tipo", [f], escritorio=True, pavimento_id="p2") == \
        "Det. armadura das vigas"
    assert em.titulo_sugerido("Formas", "Tipo", []) == "Formas — Tipo"            # o modelo provisório não muda


def test_folha_de_vigas_em_ordem_crescente():
    """Referência 028: V131, V132… em ordem crescente na folha e na tabela geral (V2 antes de V10)."""
    from estructo.desenho import relacao_prancha as rp
    from tests.test_prancha_blocos_p7n import _doc_com_ferro, _edificio_com
    docs = []
    for nome in ("V10", "V2", "V1"):
        d = _doc_com_ferro(nome)
        d.tipo = "armadura_viga"
        docs.append(d)
    e, folha = _edificio_com(docs, conteudo="Armação de vigas")
    assert [b.titulo for b in rp.relacao(e, folha.id)] == ["V1", "V2", "V10"]


def test_armacao_sem_escala_no_assunto():
    """005 e 028: o assunto da prancha de armação não leva a escala (os títulos dos detalhes dizem «(ESCALA 1:25)»)."""
    e = Edificio("Ed", pavimentos=[Pavimento("Fundação", 0.0, 3.0)])
    f = em.Folha("Det. armadura dos blocos", "Armação de fundações", "A1", e.pavimentos[0].id)
    e.folhas.append(f)
    d = cb.dados_do_carimbo(Projeto(obra=Obra("Obra"), edificios=[e]), e, f, CriteriosPranchas())
    d["escala"] = "1:25"
    p = fl.papel_da_folha(f, CriteriosPranchas())
    textos = [x.texto for x in cb.desenhar(p, d, CriteriosPranchas()) if x.tipo == "texto"]
    assert "ESCALA 1:25" not in textos
    d["armadura"] = False
    assert "ESCALA 1:25" in [x.texto for x in cb.desenhar(p, d, CriteriosPranchas()) if x.tipo == "texto"]


def test_continuacao_com_o_mesmo_assunto_no_carimbo():
    """EO.5 (decisão do Eng. Rodrigo, 07/12/2026): as folhas de continuação levam o assunto da primeira, sem o número
    («ARMADURA DOS PILARES» nas três folhas da entrega real da OBRA-3); a lista de emissão mantém o número."""
    from types import SimpleNamespace
    from estructo.desenho.carimbo import titulo_sem_continuacao
    f1 = em.Folha("Armadura dos pilares", "Armação de pilares", "A1", "")
    f2 = em.Folha("Armadura dos pilares 2", "Armação de pilares", "A1", "")
    f3 = em.Folha("Armadura dos pilares 3", "Armação de pilares", "A1", "")
    ed = SimpleNamespace(folhas=[f1, f2, f3])
    assert [titulo_sem_continuacao(ed, f) for f in (f1, f2, f3)] == ["Armadura dos pilares"] * 3
    sozinha = em.Folha("Corte 2", "Cortes", "A1", "")
    assert titulo_sem_continuacao(SimpleNamespace(folhas=[sozinha]), sozinha) == "Corte 2"


def test_assunto_da_locacao_diz_o_que_loca():
    """EO.1/OBRA-3 R02 (08/12/2026), entrega 002 (002-SCO-PE-FOR-LOC-R01): ASSUNTO «LOCAÇÃO DE SAPATAS E PILARES» em
    cima e «PLANTA DE LOCAÇÃO» embaixo (o título da planta sem «PLANTA DE»), não o nome do pavimento Fundação."""
    from estructo.modelo.elementos import Sapata
    e = Edificio("Ed", pavimentos=[Pavimento("00-TOPO-FUND", 0.0, 3.0)])
    pav = e.pavimentos[0]
    pav.tipo = em.TIPO_FUNDACAO
    f = em.Folha("Planta de locação", "Formas", "A1", pav.id)
    e.folhas.append(f)
    projeto = Projeto(obra=Obra("Obra"), edificios=[e])
    c = CriteriosPranchas()
    pav.sapatas = [Sapata.__new__(Sapata)]
    linhas = cb.dados_do_carimbo(projeto, e, f, c)["titulo"]
    assert linhas[:2] == ["LOCAÇÃO DE SAPATAS E PILARES", "Planta de locação"]
    pav.sapatas = []
    assert cb.dados_do_carimbo(projeto, e, f, c)["titulo"][0] == "LOCAÇÃO DOS PILARES"
    # pavimento comum: a planta de fôrmas diz «PAVIMENTO» e o nome curto (test_assunto_das_formas_como_a_entrega)
    assert _assunto("Planta de fôrmas", "Formas", "02-Terreo")[0] == "PAVIMENTO TERREO"


def test_assunto_das_formas_como_a_entrega():
    """OBRA-3 R02, folha 010 (09/12/2026): as plantas de fôrmas da entrega real (009, 021, 029) dizem no assunto
    «PAVIMENTO TÉRREO / PLANTA DE FÔRMAS / QUANTITATIVOS/DET. TÍPICO» (no lugar da escala); a de armação de vigas do
    mesmo pavimento (010 da entrega) segue «01-TERREO / ARMADURA DE VIGAS»."""
    e = Edificio("Ed", pavimentos=[Pavimento("01-TERREO", 0.0, 3.0)])
    e.pavimentos[0].tipo = "Térreo"
    f = em.Folha("Planta de fôrmas", "Formas", "A1", e.pavimentos[0].id)
    e.folhas.append(f)
    c = CriteriosPranchas()
    d = cb.dados_do_carimbo(Projeto(obra=Obra("Obra"), edificios=[e]), e, f, c)
    d["escala"] = "1:50"
    textos = [x.texto for x in cb.desenhar(fl.papel_da_folha(f, c), d, c)
              if x.tipo == "texto" and x.campo == "assunto" and x.texto != "ASSUNTO"]
    assert textos == ["PAVIMENTO TÉRREO", "PLANTA DE FÔRMAS", "QUANTITATIVOS/DET. TÍPICO"]
    assert _assunto("Det. armadura das vigas", "Armação de vigas", "01-TERREO")[0] == "01-TERREO"


def test_assunto_da_folha_com_pavimento_encartado(monkeypatch):
    """OBRA-3 R02, 012 da entrega: a folha da Superior com a Cob. Hall encartada diz «PAV. SUPERIOR / COB. HALL /
    PLANTA DE FÔRMAS / QUANTITATIVOS/DET. TÍPICO» (antes: «02-SUPERIOR / 03-HALL», sem a terceira linha)."""
    e = Edificio("Ed", pavimentos=[Pavimento("02-SUPERIOR", 13.95, 3.0), Pavimento("03-HALL", 16.2, 3.0)])
    f = em.Folha("Planta de fôrmas", "Formas", "A1", e.pavimentos[0].id)
    e.folhas.append(f)
    monkeypatch.setattr(cb, "_encartados_na_folha", lambda ed, fo, pav: [e.pavimentos[1]])
    c = CriteriosPranchas()
    d = cb.dados_do_carimbo(Projeto(obra=Obra("Obra"), edificios=[e]), e, f, c)
    d["escala"] = "1:50"
    textos = [x.texto for x in cb.desenhar(fl.papel_da_folha(f, c), d, c)
              if x.tipo == "texto" and x.campo == "assunto" and x.texto != "ASSUNTO"]
    assert textos == ["PAV. SUPERIOR / COB. HALL", "PLANTA DE FÔRMAS", "QUANTITATIVOS/DET. TÍPICO"]


def test_assunto_da_folha_das_vigas_protendidas():
    """OBRA-3 R02, 016 da entrega: «02-SUPERIOR / DET. ARMADURA VIGAS / VIGAS PROTENDIDAS»; o título da folha é o
    próprio das protendidas, para não sair «(2)» depois da folha das vigas do pavimento."""
    e = Edificio("Ed", pavimentos=[Pavimento("02-SUPERIOR", 13.95, 3.0)])
    c = CriteriosPranchas()
    pav = e.pavimentos[0]
    vigas = em.Folha(em.titulo_sugerido("Armação de vigas", pav.nome, e.folhas, True, pav.id, c), "Armação de vigas",
                     "A1", pav.id)
    e.folhas.append(vigas)
    titulo = em.titulo_sugerido("Armação de vigas protendidas", pav.nome, e.folhas, True, pav.id, c)
    assert "(2)" not in titulo
    f = em.Folha(titulo, "Armação de vigas protendidas", "A1", pav.id)
    e.folhas.append(f)
    d = cb.dados_do_carimbo(Projeto(obra=Obra("Obra"), edificios=[e]), e, f, c)
    textos = [x.texto for x in cb.desenhar(fl.papel_da_folha(f, c), d, c)
              if x.tipo == "texto" and x.campo == "assunto" and x.texto != "ASSUNTO"]
    assert textos == ["02-SUPERIOR", "DET. ARMADURA DAS VIGAS", "VIGAS PROTENDIDAS"]
