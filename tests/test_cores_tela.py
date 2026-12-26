"""Pedido do Eng. Rodrigo de 16/11/2026: as cores da tela dos editores e da prévia do detalhe, tiradas das capturas de
referência do escritório (viga V202, sapata S2, bloco B10, pilar P3 e P4 Lance 1). Oráculo: as cores lidas nas
capturas, item a item da mensagem dele."""
from estructo.desenho import cores_tela as ct


def test_lista_do_pedido():
    assert ct.aci_na_tela("viga", "Título", "texto", "V202") == ct.VERMELHO
    assert ct.aci_na_tela("viga", "Forma", "linha") == ct.BRANCO                 # linhas do gabarito
    assert ct.aci_na_tela("viga", "Cotas dos estribos", "linha") == ct.VERDE     # faixa de estribos
    assert ct.aci_na_tela("viga", "Cotas dos estribos", "cota") == ct.VERDE
    assert ct.aci_na_tela("viga", "Armaduras", "ferro") == ct.CIANO
    assert ct.aci_na_tela("viga", "Estribos e grampos na seção", "linha") == ct.MAGENTA   # dentro do gabarito
    assert ct.cores_do_ferro("viga", "Armaduras") == (ct.CIANO, ct.VERDE, ct.AMARELO)    # texto dos ferros amarelo
    # seção transversal da viga: contorno branco, hachura sólida cinza, ferro em corte branco
    assert ct.aci_na_tela("viga", "Forma no corte", "linha") == ct.BRANCO
    assert ct.aci_na_tela("viga", "Hachura do concreto", "hachura") == ct.CINZA_HACHURA
    assert ct.aci_na_tela("viga", "Barras cortadas", "linha") == ct.BRANCO


def test_fundacoes_e_pilares_pelas_capturas():
    assert ct.aci_na_tela("sapata", "Barras cortadas", "linha") == ct.VERMELHO
    assert ct.aci_na_tela("sapata", "Lastro de concreto magro", "linha") == ct.VERMELHO
    assert ct.aci_na_tela("sapata", "Pilares", "linha") == ct.LARANJA
    assert ct.aci_na_tela("sapata", "Pilares", "hachura") == ct.MARROM_HACHURA
    assert ct.aci_na_tela("bloco", "Pilar", "hachura") == 0                       # bloco: só o contorno
    assert ct.aci_na_tela("sapata", "Distribuição e cotas", "texto", "124") == ct.AMARELO   # comprimento da barra
    assert ct.aci_na_tela("sapata", "Distribuição e cotas", "texto", "8 N2 C/12") == ct.VERDE
    assert ct.aci_na_tela("sapata", "Distribuição e cotas", "texto", "PREVER ARRANQUES") == ct.VERDE
    assert ct.aci_na_tela("pilar_lance", "Pilar (seção)", "hachura") == ct.MARROM_HACHURA
    assert ct.aci_na_tela("pilar_lance", "Pilar (seção)", "linha") == ct.BRANCO
    assert ct.pontilhado_na_tela("pilar_lance", "Pilar (seção)", "linha")
    assert not ct.pontilhado_na_tela("sapata", "Pilares", "linha")
    assert ct.aci_na_tela("pilar_lance", "Cotas e textos", "texto", "6 N1 ø 10 C=247") == ct.VERDE
    assert ct.aci_na_tela("pilar_lance", "Cotas e textos", "texto", "1:25") == ct.BRANCO
    assert ct.aci_na_tela("pilar_lance", "Indicação dos níveis e moldura", "texto", "Térreo") == ct.BRANCO


def test_muro_de_arrimo_pela_referencia_de_16_11():
    """Referência do muro (16/11/2026): sem hachura, ferro ciano dentro da forma, níveis amarelos, barras cortadas
    vermelhas, escala branca e distribuição na cota verde."""
    from estructo.desenho import cores_tela as ct
    assert ct.aci_na_tela("muro", "Hachura do concreto", "hachura") == 0
    assert ct.aci_na_tela("muro", "Barras na seção", "linha") == ct.CIANO
    assert ct.aci_na_tela("muro", "Níveis", "nivel", "+220") == ct.AMARELO
    assert ct.aci_na_tela("muro", "Barras cortadas", "linha") == ct.VERMELHO
    assert ct.aci_na_tela("muro", "Forma", "linha") == ct.BRANCO
    assert ct.aci_na_tela("muro", "Título", "texto", "MURO DE ARRIMO EM L-INT H=250") == ct.VERMELHO
    assert ct.aci_na_tela("muro", "Título", "texto", "M1  L = 1600 cm (ESCALA 1:25)") == ct.BRANCO
    assert ct.texto_da_cota_na_tela("17x12 N6 C/12") == ct.VERDE
    # 06/12/2026 (estilo de cota dos detalhes, Eng. Rodrigo: «texto verde»): a medida também verde; antes 0 (branca)
    assert ct.texto_da_cota_na_tela("250") == ct.VERDE
    assert ct.aci_na_tela("viga", "Estribos na seção", "linha") == ct.MAGENTA      # a viga não muda


def test_contorno_da_viga_branco_e_traco_da_faixa_verde():
    """Eng. Rodrigo, 23/11/2026 12h42: o gabarito (a forma do elemento) branco na tela; a impressão não muda. Na viga o
    contorno está no nível «Contorno, cotas e textos», que antes saía verde pelo «cotas» do nome. O traço de chamada
    da faixa nesse nível, que passa pela ponta (2; 0) da faixa, segue verde; o que não passa, não."""
    assert ct.aci_na_tela("viga", "Contorno, cotas e textos", "linha") == ct.BRANCO
    assert ct.aci_na_tela("viga", "Contorno, cotas e textos", "cota") == ct.VERDE
    assert ct.traco_de_faixa([(2.0, -0.1), (2.0, 0.1)], [(2.0, 0.0)], 0.025)
    assert not ct.traco_de_faixa([(2.1, -0.1), (2.1, 0.1)], [(2.0, 0.0)], 0.025)


def test_tique_da_cota_cruza_a_linha():
    """O tique a 45° (0,15 de lado) cruzando a linha de cota em (1; 2) e a chamada vertical que a atravessa: verdes."""
    assert ct.traco_de_cota([(0.95, 1.95), (1.05, 2.05)], [[(0.8, 2.0), (2.2, 2.0)]], 0.025)
    assert ct.traco_de_cota([(1.0, 1.8), (1.0, 2.18)], [[(0.8, 2.0), (2.2, 2.0)]], 0.025)
    assert not ct.traco_de_cota([(3.0, 1.8), (3.0, 2.18)], [[(0.8, 2.0), (2.2, 2.0)]], 0.025)


def test_sapatas_e_blocos_ferro_ciano_em_tudo():
    """Eng. Rodrigo, 24/11/2026: nas sapatas e nos blocos o ferro sai ciano em tudo (planta, cortes A e B, estribo do
    corte e croquis); nas vigas e nos pilares o estribo na seção continua magenta."""
    for nivel in ("Armaduras", "Ferro do estribo no corte", "Barras em planta", "Armaduras: 2º U da pele"):
        assert ct.aci_na_tela("bloco", nivel, "linha") == ct.CIANO, nivel
    assert ct.aci_na_tela("bloco", "Armaduras", "ferro") == ct.CIANO
    assert ct.aci_na_tela("sapata", "Barras na planta e no corte", "linha") == ct.CIANO
    assert ct.aci_na_tela("sapata", "Ferros", "ferro") == ct.CIANO
    assert ct.aci_na_tela("pilar", "Estribos e grampos na seção", "linha") == ct.MAGENTA


def test_pilar_no_corte_da_sapata_branco():
    """Eng. Rodrigo, 24/11/2026: o pilar nos cortes da sapata (e da viga alavanca) sai branco, a mesma cor da forma; na
    planta segue laranja."""
    assert ct.aci_na_tela("sapata", "Pilar no corte", "linha") == ct.BRANCO
    assert ct.aci_na_tela("alavanca", "Pilar no corte", "linha") == ct.BRANCO
    assert ct.aci_na_tela("sapata", "Pilares", "linha") == ct.LARANJA
