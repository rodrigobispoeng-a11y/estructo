"""C.9.7: corte esquemático no desenho-modelo do Eng. Rodrigo (DUVIDAS D-07), estilo padrão.

Edifício FICTÍCIO (nomes e cotas inventados). Oráculos manuais: numeração contada à mão, pés-direitos
= diferenças de cota escritas à mão, marcadores escritos à mão."""
import pytest
from PySide6.QtCore import QPoint, QSettings, Qt

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, Vento
from estructo_ui.janelas.edificio import JanelaEdificio
from estructo_ui.preferencias import Preferencias
from estructo_ui.widgets.corte_esquematico import (
    CorteEsquematico, EstiloCorteModelo, EstiloCorteProvisorio, NivelCorte, PainelCorte, acima_do_ultimo_tipo,
    cadeia_de_pes_direitos, cota_do_terreno, formatar_marcador, numerar_niveis, ordenar,
)


def _niveis(selecionado: str = "") -> list[NivelCorte]:
    """Fundação -1,50 (h 0); Térreo -1,50 (h 3,20); Lazer 1,70 (h 3,50); Tipo 1..3 a partir de 5,20
    (h 3,00); Rooftop 14,20 (h 3,10); Reserva 17,30 (h 2,50); Cobertura 19,80."""
    dados = [("f", "Fundação", -1.50, 0.0, "Fundação", 1), ("t", "Térreo", -1.50, 3.20, "Térreo", 1),
             ("l", "Lazer", 1.70, 3.50, "Outro", 1)]
    dados += [("p", f"Tipo {k}", 5.20 + (k - 1) * 3.00, 3.00, "Tipo", k) for k in (1, 2, 3)]
    dados += [("r", "Rooftop", 14.20, 3.10, "Outro", 1), ("x", "Reserva", 17.30, 2.50, "Outro", 1),
              ("c", "Cobertura", 19.80, 3.00, "Cobertura", 1)]
    return [NivelCorte(ch, ti, co, al, ch == selecionado, rep, tp) for ch, ti, co, al, tp, rep in dados]


def _corte(qtbot, niveis=None, largura=420, altura=1400) -> CorteEsquematico:
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    corte.resize(largura, altura)
    corte.definir_niveis(niveis if niveis is not None else _niveis())
    corte.grab()                                           # força o paintEvent
    return corte


def test_estilo_padrao_e_o_modelo_sem_nota_provisoria(qtbot):
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    assert isinstance(corte.estilo, EstiloCorteModelo)
    painel = PainelCorte()
    qtbot.addWidget(painel)
    assert isinstance(painel.corte.estilo, EstiloCorteModelo)
    assert "provisória" not in painel.nota.text().lower()
    # trocar para o provisório devolve a nota; voltar ao modelo tira de novo
    painel.definir_estilo(EstiloCorteProvisorio())
    assert "provisória" in painel.nota.text().lower() and not painel.seletor_fundacao.isEnabled()
    painel.definir_estilo(EstiloCorteModelo())
    assert "provisória" not in painel.nota.text().lower() and painel.seletor_fundacao.isEnabled()


def test_numeracao_fundacao_zero_e_demais_de_baixo_para_cima(qtbot):
    niveis = ordenar(_niveis())
    # oráculo contado à mão: Fundação 0, Térreo 1, Lazer 2, Tipo 1..3 = 3..5, Rooftop 6, Reserva 7, Cobertura 8
    assert list(zip((n.titulo for n in niveis), numerar_niveis(niveis))) == [
        ("Fundação", 0), ("Térreo", 1), ("Lazer", 2), ("Tipo 1", 3), ("Tipo 2", 4), ("Tipo 3", 5),
        ("Rooftop", 6), ("Reserva", 7), ("Cobertura", 8)]
    corte = _corte(qtbot)
    assert sorted(corte.estilo.registro.rotulos, key=lambda r: r[1]) == [
        ("Fundação", 0, False), ("Térreo", 1, False), ("Lazer", 2, False), ("Tipo 1", 3, False),
        ("Tipo 2", 4, False), ("Tipo 3", 5, False), ("Rooftop", 6, False), ("Reserva", 7, False),
        ("Cobertura", 8, False)]


def test_sem_tipo_informado_altura_zero_e_fundacao():
    niveis = ordenar([NivelCorte("t", "Térreo", 0.0, 3.0), NivelCorte("f", "Fundação", 0.0, 0.0),
                      NivelCorte("c", "Cobertura", 3.0, 3.0)])
    assert numerar_niveis(niveis) == [0, 1, 2]


def test_estreitamento_acima_do_ultimo_tipo(qtbot):
    niveis = ordenar(_niveis())
    assert [n.titulo for n, a in zip(niveis, acima_do_ultimo_tipo(niveis)) if a] == ["Rooftop", "Reserva",
                                                                                      "Cobertura"]
    corte = _corte(qtbot)
    # andares desenhados só com o núcleo: os de Rooftop e Reserva (a Cobertura é só a laje do topo)
    assert corte.estilo.registro.estreitos == ["Rooftop", "Reserva"]
    # sem nenhum "Tipo", nada estreita
    sem_tipo = [NivelCorte(n.chave, n.titulo, n.cota, n.altura, tipo="Outro") for n in niveis]
    assert not any(acima_do_ultimo_tipo(sem_tipo))


def test_cadeia_de_pes_direitos_igual_as_diferencas_de_cota(qtbot):
    # oráculo à mão: -1,50 → 1,70 = 3,20; 1,70 → 5,20 = 3,50; 3 × 3,00; 14,20 → 17,30 = 3,10;
    # 17,30 → 19,80 = 2,50 (a Fundação na mesma cota do Térreo não gera intervalo)
    cadeia = cadeia_de_pes_direitos(ordenar(_niveis()))
    assert [round(d, 9) for _a, _b, d in cadeia] == [3.20, 3.50, 3.00, 3.00, 3.00, 3.10, 2.50]
    assert all(b - a == pytest.approx(d) for a, b, d in cadeia)
    corte = _corte(qtbot)
    assert corte.estilo.registro.pes_direitos == ["3,20", "3,50", "3,00", "3,00", "3,00", "3,10", "2,50"]


def test_marcadores_de_nivel_com_sinal(qtbot):
    assert formatar_marcador(61.35) == "+61,35m"
    assert formatar_marcador(-1.9) == "-1,90m"
    assert formatar_marcador(0.0) == "+0,00m" and formatar_marcador(-0.001) == "+0,00m"
    assert formatar_marcador(1234.5) == "+1.234,50m"
    corte = _corte(qtbot)
    assert corte.estilo.registro.marcadores == ["-1,50m", "+1,70m", "+5,20m", "+8,20m", "+11,20m", "+14,20m",
                                                "+17,30m", "+19,80m"]


def test_clique_sobre_a_cota_a_direita_e_no_andar(qtbot):
    corte = _corte(qtbot)
    cotas, andares = [], []
    corte.cotaClicada.connect(lambda chave, rep: cotas.append((chave, rep)))
    corte.nivelClicado.connect(andares.append)
    x = int(corte.x_coluna_cotas())
    assert corte.na_coluna_de_cotas(x) and not corte.na_coluna_de_cotas(30)
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(x, int(corte.y_da_cota(8.20))))
    assert cotas == [("p", 2)]                                       # Tipo 2
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(x, int(corte.y_da_cota(-1.50))))
    assert cotas[-1] == ("t", 1)                                     # mesma cota: o Térreo, não a Fundação
    # clique no corpo (fora da coluna das cotas), no meio do andar do Lazer: seleciona o pavimento
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(60, int(corte.y_da_cota(3.45))))
    assert andares == ["l"] and len(cotas) == 2
    # modo Definir cota: o clique no andar também vale
    corte.definir_modo_cota(True)
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(60, int(corte.y_da_cota(3.45))))
    assert cotas[-1] == ("l", 1)


def test_escala_vertical_proporcional_as_cotas(qtbot):
    corte = _corte(qtbot)
    # topo do desenho = laje do nível mais alto (19,80); base = -1,50
    y_base, y_topo = corte.y_da_cota(-1.50), corte.y_da_cota(19.80)
    assert y_base == pytest.approx(corte.height() - EstiloCorteModelo.MARGEM_BASE)
    assert y_topo == pytest.approx(EstiloCorteModelo.MARGEM_TOPO)
    # 3,00 m de Tipo valem 3,00 / 21,30 da altura útil
    assert corte.y_da_cota(5.20) - corte.y_da_cota(8.20) == pytest.approx((y_base - y_topo) * 3.00 / 21.30)


def test_selecao_discreta_so_a_ocorrencia_em_destaque(qtbot):
    corte = _corte(qtbot, _niveis("p"))
    reg = corte.estilo.registro
    # selecionado pela tabela (pavimento inteiro): destaque na ocorrência mais baixa; as outras só marcadas
    assert corte.ocorrencia_destacada() == ("p", 1)
    assert reg.destacados == ["Tipo 1"] and reg.marcados == ["Tipo 2", "Tipo 3"]
    assert [r[0] for r in reg.rotulos if r[2]] == ["Tipo 1"]                          # negrito só nele
    # clique no andar do Tipo 3: o destaque passa para essa ocorrência
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(60, int(corte.y_da_cota(12.70))))
    corte.grab()
    reg = corte.estilo.registro
    assert corte.ocorrencia_destacada() == ("p", 3)
    assert reg.destacados == ["Tipo 3"] and reg.marcados == ["Tipo 1", "Tipo 2"]
    # Fundação de altura zero selecionada: rótulo em negrito com contorno
    corte = _corte(qtbot, _niveis("f"))
    assert corte.estilo.registro.destacados == ["Fundação"]
    assert [r for r in corte.estilo.registro.rotulos if r[2]] == [("Fundação", 0, True)]
    # o topo (Cobertura) também
    corte = _corte(qtbot, _niveis("c"))
    assert corte.estilo.registro.destacados == ["Cobertura"]


def test_fundacao_blocos_e_estacas_ou_sapatas(qtbot):
    corte = _corte(qtbot)
    reg = corte.estilo.registro
    assert corte.fundacao() == "estacas"
    # uma estaca por bloco, como no desenho-modelo
    assert (reg.fundacao, reg.apoios, reg.estacas, reg.sapatas) == ("estacas", 4, 4, 0)
    corte.definir_fundacao("sapatas")
    corte.grab()
    reg = corte.estilo.registro
    assert (reg.fundacao, reg.apoios, reg.estacas, reg.sapatas) == ("sapatas", 4, 0, 4)
    with pytest.raises(ValueError):
        corte.definir_fundacao("tubulões")


def test_seletor_de_fundacao_no_painel_e_preferencia(qtbot):
    from estructo_ui import janela_principal
    painel = PainelCorte()
    qtbot.addWidget(painel)
    seletor = painel.seletor_fundacao
    assert [seletor.itemText(i) for i in range(seletor.count())] == ["Blocos e estacas", "Sapatas"]
    assert seletor.currentData() == "estacas" and painel.rotulo_fundacao.text() == "Fundação:"
    seletor.setCurrentIndex(seletor.findData("sapatas"))
    assert painel.corte.fundacao() == "sapatas"
    # lembrada nas preferências do usuário: o próximo painel abre com sapatas
    assert Preferencias(janela_principal.configuracoes_do_usuario()).ler_fundacao_corte() == "sapatas"
    outro = PainelCorte()
    qtbot.addWidget(outro)
    assert outro.seletor_fundacao.currentData() == "sapatas" and outro.corte.fundacao() == "sapatas"


def test_preferencia_de_fundacao_estragada_volta_ao_padrao(tmp_path):
    cfg = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
    cfg.setValue("preferencias/corte/fundacao", "tubulões")
    pref = Preferencias(cfg)
    assert pref.ler_fundacao_corte() == "estacas" and pref.corrigidas_corte == ["corte/fundacao"]
    with pytest.raises(ValueError):
        pref.gravar_fundacao_corte("radier")


def test_terreno_informado_ou_terreo(qtbot):
    niveis = ordenar(_niveis())
    assert cota_do_terreno(niveis, None) == -1.50                     # cota do Térreo
    assert cota_do_terreno(niveis, 0.35) == 0.35                      # informada (vento)
    assert cota_do_terreno([NivelCorte("a", "A", 2.0, 3.0, tipo="Outro")], None) == 2.0
    corte = _corte(qtbot)
    assert corte.estilo.registro.terreno == -1.50
    corte.definir_terreno(0.35)
    corte.grab()
    assert corte.estilo.registro.terreno == 0.35


def _janela(qtbot, vento=None) -> JanelaEdificio:
    e = Edificio("Torre Fictícia", "residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=4), Pavimento("Rooftop", 15.0, 3.0, "Outro"),
        Pavimento("Cobertura", 18.0, 3.0, "Cobertura")])
    e.vento = vento
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    j = JanelaEdificio(e, projeto=projeto)
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    return j


def test_janela_passa_tipo_e_terreno_ao_corte(qtbot):
    j = _janela(qtbot, Vento(cota_terreno=1.25, origens={"cota_terreno": "levantamento (exemplo)"}))
    assert {n.titulo: n.tipo for n in j.corte.niveis()}["Rooftop"] == "Outro"
    assert j.corte.terreno() == 1.25
    j.corte.grab()
    assert j.corte.estilo.registro.estreitos == ["Rooftop"]
    j2 = _janela(qtbot)
    assert j2.corte.terreno() is None


def test_definir_cota_pelo_clique_na_cota_do_modelo_e_cancelar(qtbot, monkeypatch):
    j = _janela(qtbot)
    monkeypatch.setattr(JanelaEdificio, "pedir_cota", lambda self, titulo, atual: 100.0)
    rooftop = next(n for n in j.corte.niveis() if n.titulo == "Rooftop")
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton,
                     pos=QPoint(int(j.corte.x_coluna_cotas()), int(j.corte.y_da_cota(rooftop.cota))))
    # delta = 100,00 − 15,00 = 85,00 em todas as cotas (oráculo manual)
    assert {p.nome: p.cota for p in j.edificio().pavimentos} == {
        "Fundação": pytest.approx(85.0), "Térreo": pytest.approx(85.0), "Tipo": pytest.approx(88.0),
        "Rooftop": pytest.approx(100.0), "Cobertura": pytest.approx(103.0)}
    j.corte.grab()
    assert j.corte.estilo.registro.marcadores[-1] == "+103,00m"


def test_janela_ampliada_usa_o_mesmo_corte_e_devolve_ao_fechar(qtbot, monkeypatch):
    j = _janela(qtbot)
    painel = j.painel_corte
    assert painel.botao_ampliar.text() == "Ampliar" and not painel.botao_ampliar.icon().isNull()
    painel.botao_ampliar.click()
    ampliada = painel.janela_ampliada
    assert ampliada is not None and ampliada.isVisible()
    assert painel.rolagem.window() is ampliada and painel.corte is j.corte         # mesmo widget
    assert painel.aviso_ampliado.isVisible() and not painel.botao_ampliar.isEnabled()
    assert ampliada.width() > painel.width()
    # clique na cota funciona na janela ampliada
    monkeypatch.setattr(JanelaEdificio, "pedir_cota", lambda self, titulo, atual: 50.0)
    qtbot.wait(10)
    terreo = next(n for n in j.corte.niveis() if n.titulo == "Térreo")
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton,
                     pos=QPoint(int(j.corte.x_coluna_cotas()), int(j.corte.y_da_cota(terreo.cota))))
    assert {p.nome: p.cota for p in j.edificio().pavimentos}["Térreo"] == pytest.approx(50.0)
    # Definir cota na janela ampliada aciona o mesmo modo do painel
    ampliada.botao_definir_cota.click()
    assert painel.botao_definir_cota.isChecked() and j.corte.modo_definir_cota
    ampliada.botao_definir_cota.click()
    assert not j.corte.modo_definir_cota
    # recolher devolve o corte ao painel
    painel.botao_recolher.click()
    assert painel.janela_ampliada is None and painel.rolagem.window() is j
    assert not painel.aviso_ampliado.isVisible() and painel.botao_ampliar.isEnabled()


def _abrir_ampliada(qtbot):
    j = _janela(qtbot)
    ampliada = j.painel_corte.ampliar()
    assert j.painel_corte.rolagem.window() is ampliada
    return j, ampliada


def _devolvido(j) -> bool:
    painel = j.painel_corte
    return (painel.janela_ampliada is None and painel.rolagem.window() is j and painel.rolagem.isVisible()
            and not painel.aviso_ampliado.isVisible() and painel.botao_ampliar.isEnabled())


def test_esc_na_ampliada_devolve_o_corte(qtbot):
    j, ampliada = _abrir_ampliada(qtbot)
    qtbot.keyClick(ampliada, Qt.Key.Key_Escape)          # reject() → done(): só esconde, sem closeEvent
    assert not ampliada.isVisible()
    assert _devolvido(j)
    j.painel_corte.ampliar()                              # e pode ampliar de novo
    assert j.painel_corte.janela_ampliada is not None


def test_fechar_pela_barra_da_janela_devolve_o_corte(qtbot):
    j, ampliada = _abrir_ampliada(qtbot)
    assert ampliada.close()                               # o mesmo caminho do "X" da barra (closeEvent)
    assert _devolvido(j)


def test_recolher_com_a_ampliada_escondida(qtbot):
    j, ampliada = _abrir_ampliada(qtbot)
    # recolher pelo painel (botão "Recolher ao painel" do aviso) com a ampliada escondida
    ampliada.blockSignals(True)
    ampliada._devolvido = True                # simula o defeito antigo: escondida sem ter devolvido
    ampliada.hide()
    ampliada._devolvido = False
    ampliada.blockSignals(False)
    assert j.painel_corte.janela_ampliada is ampliada and not ampliada.isVisible()
    j.painel_corte.botao_recolher.click()
    assert _devolvido(j)
    j, ampliada = _abrir_ampliada(qtbot)
    # esconder sem passar por done/close (ex.: gerenciador de janelas): o hideEvent já devolve;
    # recolher depois continua funcionando (idempotente)
    ampliada.hide()
    j.painel_corte.recolher()
    assert _devolvido(j)
    # recolher sem janela ampliada não faz nada
    j.painel_corte.recolher()
    assert _devolvido(j)


def test_fechar_a_janela_do_edificio_fecha_a_ampliada(qtbot):
    for terminar in ("reject", "accept", "close"):
        j, ampliada = _abrir_ampliada(qtbot)
        getattr(j, terminar)()
        assert not ampliada.isVisible()
        painel = j.painel_corte
        assert painel.janela_ampliada is None and painel.rolagem.window() is j
        assert painel.botao_ampliar.isEnabled()
