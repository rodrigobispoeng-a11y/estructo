"""Edifício de exemplo do 3D (tools/exemplo_3d.py): só geometria para teste à mão, sem resultado de engenharia."""
from estructo.cena3d import Cena3D, RendererNulo
from estructo.modelo import arquivo, validar
from tools.exemplo_3d import edificio_exemplo, main, projeto_exemplo


def test_exemplo_valido_sem_erros():
    erros = [p for p in validar(projeto_exemplo()) if p.severidade == "erro"]
    assert erros == []


def test_exemplo_tem_todos_os_tipos_de_elemento_no_3d():
    e = edificio_exemplo()
    c = Cena3D(RendererNulo())
    c.carregar(e)
    tipos = {p.tipo for p in c.prismas()}
    assert {"Pilar", "Viga", "Laje"} <= tipos
    assert len(e.pilares) == 12
    tipo = next(p for p in e.pavimentos if p.tipo == "Tipo")
    assert tipo.repeticoes == 6 and any(l.furos for l in tipo.lajes) and any(l.rebaixo for l in tipo.lajes)


def test_exemplo_grava_e_abre_igual(tmp_path):
    destino = tmp_path / ("exemplo" + arquivo.EXTENSAO)
    assert main(["", str(destino)]) == 0
    aberto = arquivo.abrir(destino)
    e = aberto.edificios[0]
    assert e.nome == "Edifício Exemplo 3D" and len(e.pilares) == 12
    assert sum(len(p.vigas) for p in e.pavimentos) == sum(len(p.vigas) for p in edificio_exemplo().pavimentos)


def test_modelo_de_teste_traz_as_anotacoes_e_cargas():
    """Pedido de 11/11/2026 13h33: o arquivo de exemplo traz eixos, cortes, cargas, DFS, furo de viga e as anotações
    da planta; a base `edificio_exemplo()` continua sem eles."""
    ed = projeto_exemplo().edificios[0]
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    assert [x.nome for x in ed.eixos] == ["A", "B", "C", "D", "1", "2", "3"] and ed.cortes
    assert {d.tipo for d in tipo.desenhos} == {"Cota linear", "Título", "Nota", "Nível", "Tag", "Chamada", "Nuvem"}
    assert all(len(x.cargas) == 2 for x in tipo.lajes) and tipo.furos_viga and tipo.cortes
    assert any(v.dfs == 0.05 for v in tipo.vigas)
    base = edificio_exemplo()
    assert not base.eixos and not any(p.desenhos for p in base.pavimentos)


def test_exemplo_traz_os_recursos_recentes():
    """Pedido de 14/11/2026 06h24: o arquivo de exemplo leva sapatas, viga alavanca, blocos, muro, escada e cubetas."""
    e = projeto_exemplo().edificios[0]
    fund = next(p for p in e.pavimentos if p.nome == "Fundação")
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    assert {s.tipo for s in fund.sapatas} == {"Isolada", "Divisa", "Associada"}
    assert fund.vigas_alavanca and fund.blocos and fund.muros and tipo.escadas
    assert any(l.nervura and l.nervura.vazios for l in tipo.lajes)


def test_exemplo_completo_traz_as_pranchas_de_fundacoes(tmp_path):
    """Pedido de 15/11/2026 06h04 UTC (P.7m6): o edifício-modelo leva os detalhamentos das fundações e as folhas de
    armação montadas, aguardando emissão. A VA1 leva S1 e S2; as outras sapatas (S3 a S8) têm detalhe próprio."""
    from estructo.modelo import emissao as em
    destino = tmp_path / ("exemplo" + arquivo.EXTENSAO)
    assert main(["", str(destino)]) == 0
    e = arquivo.abrir(destino).edificios[0]
    # P.7n: a prancha de blocos entrou no edifício-modelo (detalhamento padrão de 15/11/2026: B1 de duas estacas, B2
    # de seis e B3 de uma); P.6g2: e a escada E1; P.7n2: e os pilares, iguais num detalhe só (P8 e P12 à parte: a
    # altura do bloco muda o arranque); Q.9g2 (D-254): e o detalhe das estacas pelo FundaCalc; no modelo DET-PILARES (15/11/2026) a prumada a 1:35 passa da altura útil da A1
    # e se divide em trechos de lances, como os títulos «Lances 1 - 3» do modelo
    # critério «igualar pilares iguais» desligado por padrão (Eng. Rodrigo, 19/11/2026): um detalhe por pilar
    pil = [f"{p} Lances {t}" for p in ("P6", "P7", "P10", "P11") for t in ("1 - 6", "7 - 9")] + [
        f"{p} Lances {t}" for p in ("P1", "P2", "P3", "P4", "P5", "P8", "P9", "P12") for t in ("1 - 6", "7 - 8")]
    assert sorted(d.nome for d in e.documentos) == sorted(["B1", "B2", "B3", "E1", "Estacas Ø40", "S3", "S4", "S5", "S6", "S7", "S8",
                                                           "VA1", "M1"] + pil)
    folhas = [f for f in e.folhas if f.conteudo == "Armação de fundações"]
    assert folhas and all(f.status == em.AGUARDANDO for f in folhas)
    nas_folhas = {v.documento_id for v in e.vistas_folha}
    assert {d.id for d in e.documentos} <= nas_folhas
    # P.7n3: uma planta de fôrmas por pavimento com laje ou viga, aguardando emissão
    pavs = {p.id: p.nome for p in e.pavimentos}
    formas = [f for f in e.folhas if f.conteudo == "Formas"]
    assert sorted(pavs[f.pavimento_id] for f in formas) == sorted(["Térreo", "Tipo", "Cobertura", "Reservatório"])
    assert all(f.status == em.AGUARDANDO and f.titulo == "Planta de fôrmas" for f in formas)
    titulos = {d.texto for p in e.pavimentos for d in p.desenhos if d.tipo == "Título"}
    assert {"PLANTA DE FÔRMAS DO TÉRREO", "PLANTA DE FÔRMAS DO RESERVATÓRIO"} <= titulos
    # P.6g2: a prancha da escada lisa do tipo, com o multiplicador das 6 repetições
    escadas = [f for f in e.folhas if f.conteudo == "Escadas e reservatórios"]
    assert [(pavs[f.pavimento_id], f.titulo, f.status) for f in escadas] == [
        ("Tipo", "Det. armadura das escadas", em.AGUARDANDO)]
    e1 = next(d for d in e.documentos if d.nome == "E1")
    assert e1.tipo == "armadura_escada" and e1.multiplicador == 6
    # P.7n2: as folhas do edifício (sem pavimento) da prancha de pilares, armação de partida (D-353)
    pilares = [f for f in e.folhas if f.conteudo == "Armação de pilares"]
    # (com os trechos de prumada do modelo DET-PILARES e um detalhe por pilar, padrão do critério «igualar pilares
    # iguais» desligado em 19/11/2026: cinco folhas)
    assert [(f.pavimento_id, f.titulo, f.status) for f in pilares] == [("", "Det. armadura pilares", em.AGUARDANDO)] + [
        ("", f"Det. armadura pilares {k}", em.AGUARDANDO) for k in range(2, 6)]
    # 16/11/2026: o muro M1 pelo MuroCalc (φ' do solo de fundação no exemplo), na folha «Det. armadura dos muros»
    muros = [f for f in e.folhas if f.titulo == "Det. armadura dos muros"]
    assert [(pavs[f.pavimento_id], f.status) for f in muros] == [("Fundação", em.AGUARDANDO)]


def test_exemplo_completo_processa_sem_bloqueio():
    """Pedido de 15/11/2026 09h56 UTC: o edifício-modelo não processava (S7-MURO-SOLO no muro M1, que não tinha a
    σadm do solo sob a base; S2-SECAO-IYZ nas vigas T de borda). Com o dado no exemplo e a D-385 (Iyz desprezado na
    viga T), o pórtico sai sem erro e as capacidades do solver não bloqueiam nenhum caso."""
    from estructo.analitico import cargas, portico
    from estructo.analitico.solver import snapshot as ss
    p = projeto_exemplo()
    ed = p.edificios[0]
    snap = portico.gerar(p, ed)
    assert [d.codigo for d in snap.diagnosticos if d.gravidade == "erro"] == []
    snap = cargas.carregar_portico(p, ed, snap)
    assert snap.casos
    for caso in snap.casos:
        erros, avisos = ss.capacidades(snap, caso.id)
        assert erros == [], (caso.id, [d.codigo for d in erros])
    assert "S2-SECAO-IYZ-T" in {d.codigo for d in avisos}
