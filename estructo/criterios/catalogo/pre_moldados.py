"""Critérios do catálogo: Pré-moldados (PRE.3, 24/12/2026). Sem Qt.

Só o que os Dados do edifício e as peças usam; coeficientes, içamento e desaprumo entram com as fatias que os calculam. Padrões e
diferenças para a NBR 9062:2017 na D-2781.
"""
from __future__ import annotations

from estructo.criterios.base import _DIM, _GLOBAL, DefinicaoCriterio
from estructo.unidades import KN_POR_TF

_G = "Pré-moldados"
_ESC = ("escritório", "edifício")

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("pre_moldados_fck_saque", "Pré-moldados: fck de saque e transporte, fração do fck final de pilares e lajes", _G,
                      0.30, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_saque_viga", "Pré-moldados: fck de saque e transporte das vigas, fração do fck final", _G,
                      0.50, 0.10, 1.0, "adimensional", "D-2925 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_levantamento", "Pré-moldados: fck de levantamento, fração do fck final", _G,
                      0.70, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_minimo_norma",
                      "Pré-moldados: fck automático de saque e levantamento nunca abaixo do mínimo da norma (15 MPa)",
                      _G, False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 8.2.2.2; D-2781", _ESC, _DIM, tipo="sim/não"),
    # PRE.4 (D-2786): a peça que a fábrica produz
    DefinicaoCriterio("pre_moldados_folga_viga", "Pré-moldados: folga entre a ponta da viga e o apoio", _G,
                      0.02, 0.0, 0.10, "dimensao_secao", "D-2786 (NBR 9062:2017, 3.1)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_furo_pino", "Pré-moldados: diâmetro do furo da viga para o pino do consolo", _G,
                      0.038, 0.01, 0.20, "dimensao_secao", "D-2976", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_altura_aparelho", "Pré-moldados: altura do aparelho de apoio sob a viga", _G,
                      0.01, 0.0, 0.10, "dimensao_secao", "D-2830", _ESC, _DIM),
    # PRE.6a (ADR-0022, D-2835): fator f = K/(K + 3·E·I/L) da ponta solidarizada, 0 articulada a 1 engastada
    DefinicaoCriterio("pre_moldados_engaste_vigas", "Pré-moldados: engaste padrão das vigas solidarizadas, flexão vertical", _G,
                      0.0, 0.0, 1.0, "adimensional", "ADR-0022 e D-2835", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_engaste_lateral_vigas", "Pré-moldados: engaste padrão das vigas solidarizadas, flexão lateral",
                      _G, 0.0, 0.0, 1.0, "adimensional", "ADR-0022 e D-2835", _ESC, _DIM),
    # PRE.6b (ADR-0022, D-2837): a barra rígida do eixo do apoio ao ponto em que a viga assenta
    DefinicaoCriterio("pre_moldados_ponto_de_apoio", "Pré-moldados: ponto de apoio da viga no consolo ou na aba, fração do comprimento "
                      "a partir da face", _G, 0.6667, 0.0, 1.0, "adimensional", "ADR-0022 e D-2837", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_consolo_laje_no_pilar", "Pré-moldados: laje junto do pilar apoia só na viga e chega ao consolo "
                      "(1 sim, 0 apoia também no pilar)", _G, 1.0, 0.0, 1.0, "adimensional", "D-2837", _ESC, _DIM),
    # PRE.6j (D-2975): desligado, a viga solidarizada vai até o pilar nas cargas que vêm depois da solidarização
    DefinicaoCriterio("pre_moldados_solidarizada_no_consolo", "Pré-moldados: viga solidarizada apoia no consolo", _G,
                      False, 0.0, 0.0, "adimensional", "D-2975", _ESC, _DIM, tipo="sim/não"),
    # PRE.7 (D-3610 a D-3612): rigidez, deslocamento e 2ª ordem do edifício pré-moldado
    DefinicaoCriterio("pre_moldados_tipo_edificacao", "Pré-moldados: tipo da edificação, para a rigidez dos pilares e o deslocamento", _G,
                      "Automático", 0.0, 0.0, "adimensional", "NBR 9062:2017, 5.4.3.3, tabela 7; D-3611", _ESC, _GLOBAL, tipo="escolha",
                      opcoes=("Automático", "Galpão", "Térreo com laje", "Um pavimento (mezanino)", "Vários pavimentos")),
    DefinicaoCriterio("pre_moldados_inercia_pilares_ate_1", "Pré-moldados: redução de rigidez dos pilares, galpão ou até um pavimento", _G,
                      0.40, 0.1, 1.0, "adimensional", "NBR 9062:2017, Anexo A; D-3610", _ESC, _GLOBAL),
    DefinicaoCriterio("pre_moldados_inercia_pilares_ate_4", "Pré-moldados: redução de rigidez dos pilares, vários pavimentos até 4", _G,
                      0.55, 0.1, 1.0, "adimensional", "NBR 9062:2017, Anexo A; D-3610", _ESC, _GLOBAL),
    DefinicaoCriterio("pre_moldados_inercia_pilares_mais_4", "Pré-moldados: redução de rigidez dos pilares, mais de 4 pavimentos", _G,
                      0.70, 0.1, 1.0, "adimensional", "NBR 9062:2017, Anexo A; D-3610", _ESC, _GLOBAL),
    DefinicaoCriterio("pre_moldados_inercia_vigas", "Pré-moldados: redução de rigidez das vigas armadas", _G,
                      0.50, 0.1, 1.0, "adimensional", "NBR 9062:2017, Anexo A; D-3610", _ESC, _GLOBAL),
    DefinicaoCriterio("pre_moldados_inercia_lajes", "Pré-moldados: redução de rigidez das lajes de painel alveolar e de vigota", _G,
                      0.25, 0.1, 1.0, "adimensional", "NBR 9062:2017, Anexo A; D-3610", _ESC, _GLOBAL),
    DefinicaoCriterio("pre_moldados_mulaxi", "Pré-moldados: majorar a rigidez axial dos pilares nos casos verticais", _G,
                      False, 0.0, 0.0, "adimensional", "D-3610", _ESC, _GLOBAL, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_gama_z_inteiro", "Pré-moldados: γz inteiro nos horizontais com γz entre 1,20 e 1,30, sem o 0,95", _G,
                      False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 5.1.2.12; D-3612", _ESC, _GLOBAL, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_alvenaria_encunhada", "Pré-moldados: alvenaria encunhada, com o deslocamento limitado pela NBR 6118", _G,
                      False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 5.4.3.2; D-3611", _ESC, ("estabilidade global (γz)",), tipo="sim/não"),
    # PRE.10 (ADR-0022, 4; D-3615): as etapas de montagem na envoltória
    DefinicaoCriterio("pre_moldados_etapas_gama_f", "Pré-moldados: coeficiente γf das ações nas etapas de montagem", _G,
                      1.2, 1.0, 1.5, "adimensional", "ADR-0022 e D-3615", _ESC, _GLOBAL),
    # P.12e1c2 (D-2833): o consolo dimensionado no processamento global
    DefinicaoCriterio("pre_moldados_consolo_gama_n", "Pré-moldados: coeficiente de ajustamento γn do consolo", _G,
                      1.2, 1.0, 1.5, "adimensional", "NBR 9062:2017, 7.3.1.1; D-2833", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_consolo_hk_min", "Pré-moldados: força horizontal mínima no consolo, fração da vertical", _G,
                      0.165, 0.0, 1.0, "adimensional", "D-2252 e D-2833", _ESC, _DIM),
    # D-3700: desligado, o cobrimento é o do tirante e o estribo por cima dele fica com a bitola a menos
    DefinicaoCriterio("pre_moldados_consolo_cobrimento_no_estribo", "Pré-moldados: cobrimento do consolo medido até o estribo, com o tirante por baixo dele", _G,
                      True, 0.0, 0.0, "adimensional", "D-3700 (NBR 6118:2023, 7.4.7)", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_comprimento_maximo", "Pré-moldados: comprimento máximo da peça", _G,
                      12.0, 3.0, 60.0, "comprimento", "D-2786 e D-2974 (fabricação e transporte)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_peso_maximo", "Pré-moldados: peso máximo da peça", _G,
                      24.0 * KN_POR_TF, 10.0, 1000.0, "forca", "D-2786 (içamento e transporte)", _ESC, _DIM),
    # PRE.16a (D-2788): o desenho de fôrma no formato do TQS
    DefinicaoCriterio("pre_moldados_escala_forma", "Pré-moldados: escala do desenho de fôrma da peça, 1:N", _G,
                      50.0, 10.0, 100.0, "adimensional", "D-2788", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_escala_secao", "Pré-moldados: escala das seções no desenho de fôrma, 1:N", _G,
                      25.0, 5.0, 100.0, "adimensional", "D-2788", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alca_viga",
                      "Pré-moldados: distância da alça de içamento à ponta da viga armada, fração do comprimento", _G,
                      0.20, 0.05, 0.40, "adimensional", "D-2788", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alca_viga_iguala",
                      "Pré-moldados: alça da viga onde o momento nela iguala o do meio, no lugar da fração do comprimento", _G,
                      False, 0.0, 0.0, "adimensional", "D-2970", _ESC, _DIM, tipo="sim/não"),
    # PRE.16b (D-2820): armadura única do pilar e a prancha dela
    DefinicaoCriterio("pre_moldados_alca_pilar",
                      "Pré-moldados: distância da alça de içamento à ponta do pilar, fração do comprimento", _G,
                      0.20, 0.05, 0.40, "adimensional", "D-2820", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_angulo_do_cabo", "Pré-moldados: menor ângulo do cabo de içamento com a viga ou o pilar", _G,
                      60.0, 45.0, 90.0, "angulo", "NBR 9062:2017, 5.3.3 (45° ou mais); D-4100", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_furo_pilar",
                      "Pré-moldados: distância do furo de levantamento ao topo do pilar, fração do comprimento", _G,
                      0.1667, 0.05, 0.40, "adimensional", "D-2820 e D-2974", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_furo_pilar_min", "Pré-moldados: distância mínima do furo de levantamento ao topo do pilar",
                      _G, 0.90, 0.0, 5.0, "comprimento", "D-2820", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_furo_pilar_max", "Pré-moldados: distância máxima do furo de levantamento ao topo do pilar",
                      _G, 3.50, 0.5, 10.0, "comprimento", "D-2820", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_dinamico", "Pré-moldados: coeficiente que multiplica o peso próprio no içamento", _G,
                      1.50, 1.0, 4.0, "adimensional", "D-2781 (NBR 9062:2017, 5.3.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_gama_f", "Pré-moldados: γf das situações transitórias", _G,
                      1.30, 1.0, 2.0, "adimensional", "NBR 9062:2017, 5.3.2.1; D-2820", _ESC, _DIM),
    # PRE.11a (D-2925): a peça sozinha na montagem
    DefinicaoCriterio("pre_moldados_gama_f_montagem", "Pré-moldados: γf da peça sozinha na montagem", _G,
                      1.20, 1.0, 2.0, "adimensional", "D-2925 (NBR 8681)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_escala_armadura", "Pré-moldados: escala da elevação no desenho de armadura da peça, 1:N",
                      _G, 50.0, 10.0, 100.0, "adimensional", "D-2820", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_escala_armadura_secao",
                      "Pré-moldados: escala da seção no desenho de armadura da peça, 1:N", _G,
                      25.0, 5.0, 100.0, "adimensional", "D-2820", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_forma_com_armadura", "Pré-moldados: fôrma da peça ao lado da armadura", _G,
                      True, 0.0, 0.0, "adimensional", "D-2820", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_igualar_vigas", "Pré-moldados: aço a mais admitido para vigas de mesma fôrma saírem com uma armadura só, fração "
                      "(0 = só as de armadura já igual)", _G, 0.0, 0.0, 10.0, "adimensional", "D-4540", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_igualar_pilares", "Pré-moldados: aço a mais admitido para pilares de mesma fôrma saírem com uma armadura só, fração "
                      "(0 = só os de armadura já igual)", _G, 0.0, 0.0, 10.0, "adimensional", "D-4540", _ESC, _DIM),
    # PRE.13 (D-2971): armadura mínima, estribos por região e o pilar sozinho na montagem
    DefinicaoCriterio("pre_moldados_taxa_minima_pilar", "Pré-moldados: taxa mínima de armadura longitudinal do pilar", _G,
                      0.01, 0.0, 0.04, "adimensional", "D-2971", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_estribo_pilar", "Pré-moldados: espaçamento máximo dos estribos do pilar", _G,
                      0.15, 0.05, 0.30, "dimensao_secao", "D-2971", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_estribo_consolo", "Pré-moldados: espaçamento dos estribos do pilar abaixo do consolo", _G,
                      0.05, 0.03, 0.30, "dimensao_secao", "D-2971", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_estribo_embutimento", "Pré-moldados: espaçamento dos estribos do pilar no trecho dentro do cálice", _G,
                      0.10, 0.03, 0.30, "dimensao_secao", "D-2971", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_pilar_montagem", "Pré-moldados: pilar sozinho na montagem, com as vigas de um lado só, na armadura dele", _G,
                      True, 0.0, 0.0, "adimensional", "D-2971 (NBR 9062:2017, 5.1.2.3 e 5.2.3)", _ESC, _DIM, tipo="sim/não"),
    # PRE.13b (D-2977 e D-2978): o pilar onde as vigas chegam
    DefinicaoCriterio("pre_moldados_face_do_consolo",
                      "Pré-moldados: armadura da face do pilar pelo menos igual à do tirante do consolo (desligado, só avisa)", _G,
                      False, 0.0, 0.0, "adimensional", "D-2977 (NBR 9062:2017, 7.3.3.14)", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_cintamento_topo", "Pré-moldados: cintamento do topo do pilar em que a viga assenta", _G,
                      True, 0.0, 0.0, "adimensional", "D-2978 (NBR 9062:2017, 6.2.3)", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_tensao_almofada_topo",
                      "Pré-moldados: tensão admissível da almofada no topo do pilar, em serviço, em MPa (0 = não confere)", _G,
                      7.0, 0.0, 15.0, "adimensional", "D-3626 (NBR 9062:2017, 7.2.1.6)", _ESC, _DIM),
    # PRE.14 (D-2973): cálice de fundação
    DefinicaoCriterio("pre_moldados_calice_interface", "Cálice: interface do furo com o pilar", _G, "Rugosa", 0.0, 0.0, "adimensional",
                      "NBR 9062:2017, 7.7.1.3; D-2973 e D-2974", _ESC, _DIM, tipo="escolha", opcoes=("Lisa", "Rugosa", "Com chaves")),
    DefinicaoCriterio("pre_moldados_calice_parede", "Cálice: espessura da parede do colarinho; 0 = um terço do furo, 15 cm no mínimo", _G,
                      0.0, 0.0, 1.0, "dimensao_secao", "NBR 9062:2017, 7.7.5; D-2973", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_calice_folga", "Cálice: enchimento em volta e embaixo do pilar", _G,
                      0.05, 0.02, 0.15, "dimensao_secao", "D-2973", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_calice_cobrimento", "Cálice: cobrimento por fora do colarinho; no furo, 1 cm a menos", _G,
                      0.03, 0.02, 0.08, "dimensao_secao", "NBR 9062:2017, 7.7.5; D-2973", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_calice_alfa", "Cálice: parcela da normal que as paredes levam por atrito, na suspensão e na punção", _G,
                      0.40, 0.0, 0.50, "adimensional", "NBR 9062:2017, 7.7.3; D-2973", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_calice_gama_n", "Cálice: coeficiente de ajustamento γn", _G,
                      1.2, 1.0, 1.5, "adimensional", "NBR 9062:2017, 7.7.1.2; D-2973", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_calice_somar_direcoes",
                      "Cálice: somar nas barras de canto o que as duas direções da mesma combinação pedem", _G,
                      False, 0.0, 0.0, "adimensional", "D-2973", _ESC, _DIM, tipo="sim/não"),
    # PRE.16c (D-2821): pontas da viga
    DefinicaoCriterio("pre_moldados_hd_apoio", "Pré-moldados: força horizontal no apoio da viga, fração da reação vertical", _G,
                      0.20, 0.08, 1.0, "adimensional", "D-2823 (NBR 9062:2017, 7.3.9)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_ponta_gama_n", "Pré-moldados: coeficiente de ajustamento γn das pontas da viga", _G,
                      1.2, 1.0, 1.5, "adimensional", "NBR 9062:2017, 7.3.1.1; D-2823", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_ponta_pela_norma",
                      "Pré-moldados: pontas da viga pela NBR 9062, com a distância da carga no tirante do dente", _G,
                      False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 7.4 e 7.5; D-2823", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_estribo_dente", "Pré-moldados: espaçamento dos estribos no dente da viga", _G,
                      0.05, 0.03, 0.15, "dimensao_secao", "D-2821", _ESC, _DIM),
    # PRE.6d (D-2920): a seção composta
    DefinicaoCriterio("pre_moldados_kapa_capa",
                      "Pré-moldados: κ, redutor do concreto moldado no local na rigidez da viga solidarizada", _G,
                      2.0, 1.0, 10.0, "adimensional", "D-2920", _ESC, _DIM),
    # PRE.16f (D-2824)
    DefinicaoCriterio("pre_moldados_vista_3d", "Pré-moldados: vista 3D com alças e centro de gravidade no desenho de fôrma", _G,
                      True, 0.0, 0.0, "adimensional", "D-2824", _ESC, _DIM, tipo="sim/não"),
    DefinicaoCriterio("pre_moldados_estribos_na_elevacao",
                      "Pré-moldados: estribos e laços um a um na elevação armada da viga", _G,
                      True, 0.0, 0.0, "adimensional", "D-2824", _ESC, _DIM, tipo="sim/não"),
    # PRE.8 (D-3080): laje alveolar
    DefinicaoCriterio("pre_moldados_alveolar_capa", "Laje alveolar: espessura da capa concretada no local", _G,
                      0.05, 0.03, 0.15, "dimensao_secao", "NBR 9062:2017, 7.2.4.1.4.1; D-3080", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alveolar_apoio", "Laje alveolar: entrada do painel na viga", _G,
                      0.10, 0.03, 0.30, "dimensao_secao", "D-3080", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alveolar_folga_pilar", "Laje alveolar: folga entre o painel recortado e o pilar", _G,
                      0.01, 0.0, 0.10, "dimensao_secao", "D-3080", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alveolar_recorte_minimo", "Laje alveolar: largura mínima do painel cortado", _G,
                      0.40, 0.10, 1.20, "dimensao_secao", "D-3080 (guia de fabricante)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alveolar_faixa_maxima", "Laje alveolar: largura máxima da faixa concretada no local", _G,
                      0.25, 0.0, 0.60, "dimensao_secao", "D-3080 (guia de fabricante)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alveolar_escala", "Laje alveolar: escala da planta no desenho do painel, 1:N", _G,
                      75.0, 10.0, 100.0, "adimensional", "D-3080", _ESC, _DIM),
    # PRE.23b e 23c (D-3880 e D-3881): alça e conector do painel π
    DefinicaoCriterio("pre_moldados_pi_angulo_do_cabo", "Laje π: menor ângulo do cabo de içamento com o painel", _G,
                      60.0, 45.0, 90.0, "angulo", "NBR 9062:2017, 5.3.3 (45° ou mais); D-3880", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_pi_conector", "Laje π: distância máxima entre os conectores soldados das mesas (0 = sem conector)", _G,
                      1.50, 0.0, 3.0, "comprimento", "D-3881", _ESC, _DIM),
    # PRE.8e (D-3311): vigota treliçada na montagem
    DefinicaoCriterio("pre_moldados_vigota_carga_construcao", "Vigota treliçada: sobrecarga de construção no escoramento", _G,
                      2.0, 1.0, 5.0, "pressao", "NBR 15696:2009; D-3311", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_vigota_carga_total", "Vigota treliçada: carga total mínima no escoramento", _G,
                      4.0, 0.0, 10.0, "pressao", "NBR 15696:2009; D-3311", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_vigota_distancia_escoras", "Vigota treliçada: distância máxima entre linhas de escoras", _G,
                      1.70, 0.50, 3.0, "comprimento", "D-3311 (guia de fabricante)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_vigota_balanco", "Vigota treliçada: balanço máximo no içamento", _G,
                      1.30, 0.30, 2.0, "comprimento", "D-3311 (guia de fabricante)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_vigota_entre_pontos", "Vigota treliçada: distância máxima entre pontos de içamento", _G,
                      2.40, 0.50, 4.0, "comprimento", "D-3311 (guia de fabricante)", _ESC, _DIM),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Pré-moldados",) for c in CRITERIOS}
