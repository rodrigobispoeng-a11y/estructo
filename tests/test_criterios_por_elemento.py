"""Central de critérios por elemento e comparação de um edifício com o padrão (pedidos de 08/11/2026)."""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto


def test_categorias_pedidas_existem_e_cobrem_o_catalogo():
    for nome in ("Vigas", "Pilares", "Lajes", "Formas", "Desenho", "Plotagem", "Armações"):
        assert nome in cr.CATEGORIAS
    # todo critério aparece em pelo menos uma categoria conhecida
    assert all(d.elementos and set(d.elementos) <= set(cr.CATEGORIAS) for d in cr.CATALOGO)


def test_criterio_aparece_em_cada_elemento_que_afeta():
    # oráculo pela própria definição: γc pondera o concreto de vigas, pilares, lajes e fundações (12.4.1);
    # a redução de rigidez de pilares (15.7.3) é da análise global e do pilar
    assert "gama_c" in cr.da_categoria("Vigas") and "gama_c" in cr.da_categoria("Pilares")
    assert cr.da_categoria("Pilares") == ["gama_c", "gama_s", "inercia_pilares", "portico_flexibilizar_ligacoes",
                                          "portico_mola_base_horizontal", "portico_mola_base_torcao", "portico_mola_base_rotacao", "portico_p1_comprimento",
                                          "portico_p1_fator_inercia", "portico_p1_fator_torcao", "portico_j_pilar_poligonal",   # S.3g; D-188
                                          "portico_mulaxi",                           # K.2: pórtico
                                          "portico_vtn",                              # S.11e3g (D-1054): VTN
                                          "grelha_transicao_normal_portico",   # S.13c (D-1055)
                                          "portico_transicao_multiplicador",          # D-996: MULETR
                                          "portico_divisor_torcao_pilares",           # S.11e3e (D-1052)
                                          "portico_faixa_laje_pilar_solto",           # S.11e3d (D-1050)
                                          "portico_mola_da_laje",                     # IP.2c (D-1372)
                                          "portico_giro_da_laje",                     # IP.2e (D-1373)
                                          "portico_mola_da_laje_acoplada",            # IP.2i (D-1377)
                                          "portico_recalque_da_laje",                 # IP.2k (D-1410)
                                          "grelha_apoio_elastico_independente",       # K.3: grelha
                                          "grelha_g11_fator_espessura", "grelha_g11_divisor_rotacao", "grelha_g11_divisor_z",
                                          "grelha_lance_fundacao",   # S.3g
                                          "grelha_pilar_sem_viga_no_centroide",       # D-1070
                                          "grelha_comprimento_plastificado_pilar",    # D-1070
                                          "grelha_ponta_plastificada_pilar_g11",      # D-1083
                                          "grelha_mola_secao_varia_tqs",              # D-1086
                                          "pilares_alfa_b_caso_d", "pilares_m1d_min_altera_mb", "pilares_m1d_min_parcela_fixa",
                                          "pilares_m1d_min_parcela_h", "pilares_gama_f_max_m0", "pilares_dispensa_minimo_cortante_tqs", "pilares_emenda_traspasse",
                                          "pilares_tolerancia_vertice", "pilares_bitolas_longitudinais",   # U.10e
                                          "pilares_bitolas_mistas_saltos",            # U.10b2b
                                          "pilares_lance_superior_nao_excede",        # U.10b2n (D-228)
                                          "pilares_mesma_distribuicao_lances", "pilares_uniformizar_lances",  # PG.13
                                          "pilares_minimo_so_envoltoria",  # D-1081
                                          "pilares_segunda_ordem_metodo",  # D-1080
                                          "pilares_circular_segunda_ordem",  # PG.14
                                          "pilares_envoltoria_minima_pontos",  # PG.19
                                          "pilares_selecao_bitolas_lances",
                                          "pilares_porcentagem_admissivel_lances", "pilares_engarrafamento_inclinacao",
                                          "pilares_juntar_arranque", "pilares_juntar_arranque_bitola_min",
                                          "pilares_juntar_arranque_pe_direito_max",   # U.13e3f (D-317)
                                          "pilares_arranque_sem_fundacao", "pilares_arranque_sem_fundacao_comprimento",   # D-581
                                          "pilares_acrescimo_sapata", "pilares_traspasse_reservatorio",   # FR.2a
                                          "pilares_emenda_alternada", "pilares_traspasse_balanco",
                                          "pilares_arranque_viga", "pilares_arranque_bloco_alto",
                                          "pilares_arranque_bloco_alto_altura",   # FR.2c2 (D-1162)
                                          "pilares_emenda_alternada_pe_direito",
                                          "pilares_emenda_alternada_folga",   # FR.2b
                                          "pilares_traspasse_escritorio", "pilares_unir_lances_sem_travamento", "pilares_fim_no_topo",
                                          "pilares_variacao_secao",   # D-422, D-1360, D-309, fatia 5
                                          "pilares_estribo_parede", "pilares_grampos",   # fatia 6, D-425
                                          "pilares_tirante_gama_f", "pilares_tirante_alfa_0t",   # fatia 7, D-426
                                          "pilares_estribos_traspasse",   # D-356
                                          "pilares_igualar_iguais", "pilares_modelo_detalhamento",
                                          "pilares_posicao_estribo",
                                          "pilares_escala_secao", "pilares_escala_elevacao",   # DET-PILARES
                                          "pilares_bitolas_estribos", "pilares_passo_espacamento_estribos",   # U.10c2
                                          "pilares_mapa_cores_superficie",            # U.12g
                                          "pilares_opacidade_superficie",             # 14/11
                                          "pilares_mapa_cores_tensoes",               # aparência do visualizador
                                          "detalhamento_nome_nivel"]                  # iniciais dos níveis (26/11)
    assert cr.da_categoria("Análise") == ["gama_f",
                                          "gama_g_favoravel", "psi0_variavel", "psi1_variavel", "psi2_variavel",
                                          "gama_g_excepcional", "gama_q_excepcional", "psi_excepcional",   # D-471
                                          "analise_divisoes_barra",  # S.4a
                                          "grelha_nl_taxa_minima", "grelha_nl_taxa_minima_lajes", "grelha_nl_distancia_armadura",  # S.4c
                                          "grelha_nl_metodo", "grelha_nl_etapas", "grelha_nl_escopo",  # L.6c, L.6g
                                          "grelha_nl_flechas",  # PG.12
                                          "inercia_pilares", "inercia_vigas", "inercia_lajes",
                                          "gama_z_nos_fixos", "analise_desaprumo_reducao_prumadas",
                                          "desaprumo_regra_30",
                                          "analise_acoes_horizontais", "vento_cota_s2", "alfa1_contraventamento",
                                          "favt_deslocamento_pp", "favt_deslocamento_permanente", "favt_deslocamento_variavel",
                                          "p_delta_aplicar", "p_delta_matriz_consistente",   # D-368, D-366, S.11c, D-370, D-371, ADR-0015, D-1053
                                          "els_fator_modulo",
                                          "grelha_espacamento_macica",   # D-18
                                          "portico_flexibilizar_ligacoes", "portico_lepmol", "portico_redmol",
                                          "portico_trecho_rigido", "portico_trecho_rigido_fracao_h", "portico_fator_modulo",
                                          "portico_mola_base_horizontal", "portico_mola_base_torcao", "portico_mola_base_rotacao",
                                          "muros_malha_tamanho", "muros_kv", "muros_kh_relativo",
                                          "muros_base_engastada",   # S.7b3
                                          "muros_empuxo_repouso_travado",   # S.7c
                                          "portico_p1_comprimento",
                                          "portico_p1_fator_inercia", "portico_p1_fator_torcao", "portico_j_pilar_poligonal",   # S.3g; D-188
                                          "portico_mulaxi",   # D-261
                                          "portico_vtn",   # S.11e3g (D-1054)
                                          "grelha_transicao_normal_portico",   # S.13c (D-1055)
                                          "portico_transicao_multiplicador",   # D-996: MULETR
                                          "portico_divisor_torcao_vigas",   # K.2
                                          "portico_mesa_capa_nervurada",   # S.3c3 (D-1056)
                                          "portico_secao_t", "portico_diafragma_fator_iz",   # K.2b
                                          "portico_diafragma_mestre_escravo",   # K.2d
                                          "portico_divisor_torcao_pilares",     # S.11e3e (D-1052)
                                          "portico_faixa_laje_pilar_solto",     # S.11e3d (D-1050)
                                          "portico_mola_da_laje",               # IP.2c (D-1372)
                                          "portico_giro_da_laje",               # IP.2e (D-1373)
                                          "portico_mola_da_laje_acoplada",      # IP.2i (D-1377)
                                          "portico_recalque_da_laje",           # IP.2k (D-1410)
                                          "grelha_divisor_torcao_lajes", "grelha_divisor_torcao_vigas",
                                          "grelha_apoio_elastico_independente", "grelha_redmol", "grelha_lepmol",  # K.3
                                          "grelha_g11_fator_espessura", "grelha_g11_divisor_rotacao", "grelha_g11_divisor_z",
                                          "grelha_lance_fundacao",   # S.3g
                                          "grelha_plastifica_lajes_vigas", "grelha_divisor_plastificacao",   # K.3b
                                          "grelha_desnivel_engaste", "grelha_desnivel_limite_articulado",  # FR.4a
                                          "grelha_desnivel_fator_engaste",                                 # D-1164
                                          "grelha_apoio_laje_pilar_independente",
                                          "grelha_pilar_sem_viga_no_centroide", "grelha_comprimento_plastificado_pilar",  # D-1070
                                          "grelha_ponta_plastificada_pilar_g11",      # D-1083
                                          "grelha_plastifica_lajes_pilar",
                                          "grelha_barras_rigidas_pilar", "grelha_folga_laje_viga",   # K.3d2, K.3d4
                                          "grelha_secao_t",   # K.3d7a
                                          "grelha_divisor_torcao_nervuras",   # K.3d8b
                                          "grelha_divisor_torcao_trelicadas", "grelha_trelicada_alma_retangular",
                                          "grelha_divisor_plastificacao_trelicada",
                                          "grelha_comprimento_plastificado_trelicada", "grelha_trelicada_transversais",
                                          "grelha_trelicada_faixa_borda", "grelha_trelicada_largura_faixa_borda",
                                          "grelha_divisor_plastificacao_borda_trelicada",   # S.5d4
                                          "grelha_nervurada_faixa_borda", "grelha_trelicada_transversal_borda",
                                          "grelha_trelicada_travamentos", "grelha_trelicada_macico_do_buraco",   # VI.3d
                                          "grelha_trelicada_travamento_folga_min",   # VI.10b9 (D-1280)
                                          "grelha_trelicada_reducao_transversal_borda",   # S.5d5
                                          "grelha_espacamento_trelicada",   # S.5a, S.5d3
                                          "grelha_capitel_divisor_flexao", "grelha_capitel_divisor_torcao",   # K.3d8c
                                          "grelha_trecho_rigido_vigas", "grelha_trecho_rigido_fracao_h",   # D-1078
              "grelha_carga_capitel_tqs",   # D-1076
                                          "grelha_largura_faixa_malha", "grelha_mola_secao_varia_tqs",
                                          "grelha_nervura_ate_a_face",   # D-1085, D-1086, D-1087
                                          "grelha_capitel_malha_tqs",   # K.3d5n
                                          "grelha_barra_maxima",   # K.3d6a
                                          "grelha_origem_x", "grelha_origem_y", "grelha_distancia_contorno",
                                          "grelha_distancia_face_viga",   # S.5d2
                                          "grelha_precisao_nos"]   # K.3d6b
    assert cr.da_categoria("Plotagem") == []
    with pytest.raises(ValueError):
        cr.da_categoria("Escadas inexistentes")


def test_comparar_edificio_com_padrao():
    a, b = Edificio("Torre A"), Edificio("Torre B")
    sobrescritas = [Criterio("gama_c", 1.5, "escritório"), Criterio("gama_c", 1.4, "edifício", a.id),
                    Criterio("flecha_denominador", 350.0, "edifício", a.id)]
    # Torre A: γc volta ao padrão (1,4) pela sobrescrita do edifício; flecha L/350 difere do padrão L/250
    assert cr.comparar_com_padrao(sobrescritas, "NBR 6118:2023", a.id) == {"flecha_denominador": (250.0, 350.0)}
    # Torre B: herda o escritório, γc 1,5 contra o padrão 1,4
    assert cr.comparar_com_padrao(sobrescritas, "NBR 6118:2023", b.id) == {"gama_c": (1.4, 1.5)}


# --- janela -----------------------------------------------------------------------------
from estructo_ui.janelas.criterios import JanelaCriterios  # noqa: E402


def _janela(qtbot, projeto):
    j = JanelaCriterios(projeto)
    qtbot.addWidget(j)
    j.show()
    return j


def _projeto_dois_edificios():
    a, b = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)]), Edificio("Torre B")
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[a, b],
                   criterios=[Criterio("gama_c", 1.5, "edifício", a.id)])


def test_arvore_separa_por_elemento(qtbot):
    j = _janela(qtbot, _projeto_dois_edificios())
    textos = [j.itens_categoria[c].text(0) for c in cr.CATEGORIAS]
    assert textos[2] == "Vigas (81)" and textos[3] == "Pilares (84)"   # recalque da laje (IP.2k, D-1410); rigidez acoplada da laje (IP.2i, D-1377); dispensa do estribo mínimo como o TQS (IP.2f, D-1374); giro da laje (IP.2e, D-1373); mola da laje no pórtico (IP.2c, D-1372); um lance onde o pilar atravessa nível sem travamento (D-1360); furos: 5 (FR.6, D-1241); estribo da viga de desnível: 3 (FR.4c2, D-1167); mola com a seção que varia (D-1086); laje reto mínimo da ação local (FR.3b2, D-1163); ponta plastificada da laje no G11 (D-1083); ação local na borda: 14 (FR.3a, D-1163); arranque em bloco alto (FR.2c2, D-1162); 2·ℓb no balanço e arranque em viga (FR.2c1, D-1161); mínimo só pela envoltória (D-1081); método da 2ª ordem local (D-1080); mola de giro da base (S.11h); trecho rígido da viga na grelha (K.3d5k, D-1078); mesa da capa ao lado da nervurada (S.3c3, D-1056); carga do pilar nascendo pela normal do pórtico (S.13c, D-1055); pilar sem viga no centroide e ponta plastificada (D-1070); VTN (S.11e3g, D-1054); divisor da torção dos pilares (S.11e3e, D-1052); faixa da laje no pilar solto (S.11e3d, D-1050); bitola de flexão das vigas: lista, modo, máximo de barras e folga (D-1030, 29/11); fator de torção P1 (D-188); pontos da envoltória mínima (PG.19, D-982); MULETR da transição (D-996); φ por elemento (L.6l, D-828); idade t0 da flecha diferida (L.6d, D-822); nome dos níveis (26/11); fretagem: φ, γp e mínimo de grampos (D-536, 27/11); uniformizar entre lances e 2ª ordem do circular (PG.13, PG.14, 29/11); arranque sem fundação: modo e valor fixo (D-581, 26/11); vibrador: diâmetro e todas as faces (D-522, 23/11); tirante: γf e α0t (fatia 7, D-426), estribo do pilar-parede (fatia 6), variação de seção (fatia 5, 20/11), fim no topo (D-309), traspasse do escritório (D-422), mesma distribuição entre lances (D-419, 19/11), P.17b (retificar pelos eixos), U.13e3f (3: junção do arranque, D-317), 4 do modelo de detalhamento (DET-PILARES, 15/11/2026), D-356 (estribos no traspasse), U.13e3b (engarrafamento), U.10b2n (3: uniformização entre lances), opacidade da superfície 3D (14/11), U.12g (mapa da superfície 3D), U.10b2b (bitolas mistas), U.10e (8 opções do pilar), U.10c2 (2: estribos), mapa de cores do pilar; K.2, K.2b, K.3, J.15o (viga × viga), K.3d7a e K.3d6a; S.3g (P1 em vigas e pilares, molas da base, J, G11); estribos no gabarito (18/11); protensão: ponta e massa da cordoalha (D-533) e 15 parâmetros do cálculo (23/11)
    assert "Plotagem (vazio)" in textos
    j.mostrar_categoria("Pilares")
    assert j.visiveis() == cr.da_categoria("Pilares")                  # a árvore mostra a lista da categoria
    assert j.visiveis()[:4] == ["gama_c", "gama_s", "inercia_pilares", "portico_flexibilizar_ligacoes"]
    assert j.chave_atual() in j.visiveis()
    j.mostrar_categoria("Plotagem")
    assert j.visiveis() == [] and "ainda sem critérios" in j.grupo_sobrescritas.title()
    j.mostrar_categoria("Todos os critérios")
    assert len(j.visiveis()) == len(cr.CATALOGO)


def test_mais_edificio_compara_lado_a_lado_com_o_padrao(qtbot):
    projeto = _projeto_dois_edificios()
    a, b = projeto.edificios
    j = _janela(qtbot, projeto)
    assert j.lista.columnCount() == 7
    j.comparar_edificio(a.id)
    j.comparar_edificio(b.id)
    assert j.colunas()[2:5] == ["Padrão", "Edifício: Torre A", "Edifício: Torre B"]
    r = [d.chave for d in cr.CATALOGO].index("gama_c")
    linha = [j.lista.item(r, k).text() for k in range(j.lista.columnCount())]
    # oráculo: padrão 1,4; Torre A sobrescreveu 1,5; Torre B segue o padrão
    assert linha[2:5] == ["1,400", "1,500", "1,400"]
    assert j.lista.item(r, 3).font().bold() and not j.lista.item(r, 4).font().bold()
    assert "Torre A: 1 critério(s) diferente(s)" in j.resumo_comparacao.text()
    assert "Torre B: igual ao padrão" in j.resumo_comparacao.text()
    # sobrescrita feita na janela aparece na comparação antes de aplicar
    j.lista.selectRow(r)
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(1, 0), "edifício")
    m.setData(m.index(1, 1), "Torre B")
    m.setData(m.index(1, 2), "1,6")
    assert j.lista.item(r, 4).text() == "1,600"
    j.tirar_da_comparacao(a.id)
    assert j.colunas()[3] == "Edifício: Torre B" and j.lista.columnCount() == 8
