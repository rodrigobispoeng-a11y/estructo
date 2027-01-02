"""Dicas da barra de comando (pedido do Eng. Rodrigo, 11/11/2026): todo comando, ao ser chamado (botão, atalho ou
digitado), mostra o nome e como funciona, em até três linhas. Comandos de clique na planta têm a dica escrita aqui; os
demais (janelas, listagens, processamento) recebem a dica geral do tipo de comando. Quando o comando avança de etapa
(ponto base, destino), a janela troca a dica pelo passo seguinte."""
from __future__ import annotations

ESC = "Esc cancela."
DICAS = {
    "modelagem.carga_pontual": "Força e momentos num ponto: clique no lugar e digite os valores. Vai ao pilar, à viga ou à laje sob o ponto.",
    "cargas.parede_laje": "Parede apoiada na laje: clique nos vértices, Enter, e escolha a alvenaria e a altura (ou digite a carga por metro).",
    "cargas.linear_viga": "Parede ou carga por metro só num trecho da viga: clique no início e no fim, sobre a viga.",
    "cargas.adicional_laje": "Carga por área na laje inteira: clique na laje e digite o valor.",
    "cargas.area_regiao": "Carga por área só numa parte da laje: clique nos vértices da região e Enter.",
    "cargas.reservatorio": "Peso da água de um reservatório apoiado na laje: clique no centro e escolha o modelo ou digite as medidas.",
    "cargas.impacto": "Impacto de veículo em pilar perto de via ou garagem (NBR 6120, Tabela 14). Entra só nas combinações excepcionais.",
    "cargas.empuxo": "Empuxo do aterro sobre os pilares do contorno: clique no início e no fim da linha, com o aterro à esquerda.",
    "cargas.plano_cobertura": "Telhado apoiado na estrutura: dois cantos da projeção e o tipo de telha (NBR 6120, Tabela 6).",
    "comando.modificar": "Encerra o comando em andamento e volta ao Selecionar.",
    "colocar.viga.entre_pilares": "Selecione os dois pilares (Shift soma) e tecle Enter: a viga liga os eixos deles. "
                                  "Esc cancela.",
    "desenho.cota_parametrica": "Liga e desliga a cota paramétrica: ligada, a cota que pega um vértice de pilar ou de "
                                "viga fica amarrada a ele e acompanha o elemento quando ele muda de seção ou é movido.",
    "desenho.estilo_cota": "Abre o estilo de cota do projeto: tamanho, fonte e cor do texto, símbolo da ponta, unidade "
                           "e precisão. Os tamanhos são em mm de papel e seguem a escala da vista.",
    "armaduras.detalhar": "Gera no projeto os detalhes de armação dos elementos do edifício (pilares, blocos, sapatas e "
                          "vigas alavanca, escadas lisas) pelas aplicações, num comando só, com desfazer. Detalhe "
                          "editado ou verificado não é sobrescrito: fica marcado ⚠ quando o cálculo daria outro desenho.",
    "armaduras.sapata": "Abre a aplicação de sapata: forma, pilar e arranjo das malhas no formulário, e o desenho no "
                        "arranjo do SapataCalc (planta, cortes, croquis, tabela) refeito a cada campo, com desfazer. "
                        "Salva o desenho e exporta DXF.",
    "armaduras.muro": "Selecione um muro de arrimo na planta: o detalhamento abre no editor com o arranjo do cálculo "
                      "(Calcular muro) e avisa quando o muro ou o cálculo mudaram.",
    "armaduras.escada": "Selecione uma escada na planta: o detalhamento do lance abre no editor com a armação de "
                        "partida por arranjo, editável (bitolas, espaçamentos, negativa), e avisa quando a escada mudou.",
    "armaduras.alavanca": "Abre a aplicação de viga alavanca: sapata de divisa, viga e, se quiser, a sapata do P2 no "
                          "formulário, e o desenho no arranjo do SapataCalc (planta, cortes, croquis, tabela "
                          "consolidada) refeito a cada campo, com desfazer. Salva o desenho e exporta DXF.",
    "desenho.detalhes_tipicos": "Abre a biblioteca de detalhes típicos do escritório, em categorias suas: escolha o "
                                "detalhe e clique o ponto de inserção. Só no modo fôrmas (Ctrl+P). Cadastre importando "
                                "um DXF ou com o que desenhou na planta (linhas, formas, textos e cotas selecionados).",
    "desenho.estilos_anotacao": "Abre os estilos da tag, do texto com chamada, da nota e do título da planta: altura, "
                                "fonte e cor do texto e o que é de cada um. O estilo em uso vale para os desenhos "
                                "novos; mudar um estilo muda os desenhos dele. Os estilos ficam no edifício (e no "
                                "template) e podem ser gravados como o seu padrão.",
    "editar.mover": "O elemento acompanha o mouse: clique a posição final (ou digite x;y e Enter: o "
                    "deslocamento a partir do ponto de referência). F + Enter: o elemento "
                    "volta ao lugar e você clica o ponto inicial e o final, e ele anda na direção e pela distância da "
                    "reta entre os dois. " + ESC,
    "editar.copiar": "Clique (ou digite x;y) o ponto base da cópia; depois Ctrl+V cola com a cópia presa ao mouse. " + ESC,
    "editar.colar": "A cópia acompanha o mouse pelo ponto base: clique onde ela fica (ou digite x;y e Enter: o "
                    "deslocamento a partir do original; #x;y, a coordenada absoluta). " + ESC,
    "editar.rodar": "Clique o centro, um ponto da direção de referência e um da direção final. " + ESC,
    "editar.escalar": "Textos, desenhos, anotações e sólidos de volumetria. Clique o ponto base e digite o fator (Enter), ou clique o "
                      "comprimento de referência e o novo (fator = novo / referência; depois da referência, o número digitado é o "
                      "novo comprimento). " + ESC,
    "editar.espelhar": "Clique os dois pontos do eixo de simetria; a seleção é refletida por ele. " + ESC,
    "editar.estender": "Selecione com a caixa da direita para a esquerda (cruzando); clique o ponto base e o destino: "
                       "os vértices dentro da caixa andam, os pilares cruzados andam inteiros. " + ESC,
    "editar.desfazer": "Desfaz a última alteração do modelo (Ctrl+Z).",
    "editar.refazer": "Refaz a alteração desfeita (Ctrl+Y).",
    "editar.filtro": "Escolha os tipos de elemento que a seleção pega (o filtro ativo aparece na barra de estado).",
    "editar.filtro_pilares": "A seleção pega só pilares; clique de novo para voltar a todos os tipos.",
    "editar.filtro_vigas": "A seleção pega só vigas; clique de novo para voltar a todos os tipos.",
    "editar.filtro_lajes": "A seleção pega só lajes; clique de novo para voltar a todos os tipos.",
    "editar.filtro_fundacoes": "A seleção pega só fundações (sapatas, blocos e estacas, quando lançados na planta); clique de novo para "
                                 "voltar a todos os tipos.",
    "editar.filtro_cargas": "A seleção pega só cargas (vale quando as cargas forem objetos lançados na planta; hoje "
                            "elas ficam nas lajes e vigas); clique de novo para voltar a todos os tipos.",
    "editar.filtro_cotas": "A seleção pega só cotas e textos (anotações da planta); clique de novo para voltar a todos os tipos.",
    "editar.semelhantes": "Seleciona os elementos do mesmo tipo e seção do selecionado.",
    "editar.converter": "Copia em linha ou em matriz com repetições, move, gira ou espelha a seleção por valores digitados.",
    "editar.dividir": "Divide as vigas e barras metálicas escolhidas em partes iguais ou a uma distância da ponta.",
    "editar.unir": "Une numa só as vigas, ou as barras metálicas, que se encontram pela ponta; fica a de menor número.",
    "editar.ajustar_ponta": "Leva a ponta mais perto das peças escolhidas até uma linha da planta, encurtando ou estendendo. Com "
                            "barras metálicas e outra peça escolhidas, a ponta vai até o eixo dela.",
    "editar.cortar": "Tira das vigas e barras escolhidas o que fica de um lado da linha, dentro do contorno ou dentro de outra peça. A "
                     "laje não se corta: use Abertura.",
    "editar.copiar_pavimentos": "Copia os elementos escolhidos para os pavimentos marcados, nas mesmas coordenadas.",
    "modelagem.pilar": "Clique o ponto de inserção do pilar (opções na barra de cima). F4 gira 90°, F2 troca o ponto de "
                       "inserção; cada clique lança um pilar. " + ESC,
    "modelagem.viga": "Clique o início e os pontos seguintes da viga (encadeada); U desfaz o último ponto; Enter ou "
                      "botão direito lança a viga e volta ao Selecionar. " + ESC,
    "modelagem.fundacao": "Defina o bloco na janela (estacas, diâmetro, espaçamento, folga, altura) e Aplique; depois "
                          "selecione o pilar ou os pilares (caixa ou Shift soma) e tecle Enter ou o botão direito. "
                          + ESC,
    "fundacoes.associar_pilares": "Selecione os pilares que vão nascer na mesma fundação (caixa ou Shift soma) e tecle "
                                  "Enter ou o botão direito; a janela pede o tipo e as dimensões. " + ESC,
    "fundacoes.sapata": "Defina a sapata na janela (tipo, abas ou B × L, lado da divisa, h1/h0) e Aplique; depois "
                        "selecione o pilar (ou os pilares da associada) e tecle Enter ou o botão direito. " + ESC,
    "fundacoes.sapata_corrida": "Defina a parede (largura e carga), o solo e a altura na janela e Aplique; depois clique "
                                "os pontos do eixo da parede e tecle Enter ou o botão direito. " + ESC,
    "fundacoes.tubulao": "Defina o fuste, a base e o comprimento na janela e Aplique; depois selecione o pilar e tecle Enter ou o "
                         "botão direito. " + ESC,
    "fundacoes.viga_alavanca": "Defina a seção na janela e Aplique; depois selecione a sapata de divisa e o equilíbrio "
                               "(outra sapata ou um pilar) e tecle Enter ou o botão direito. " + ESC,
    "fundacoes.calcular_bloco": "Selecione um bloco na planta: a janela pede os esforços por pilar e abre o "
                                "visualizador (reações, bielas e tirantes).",
    "geotecnia.sondagem": "Clique onde fica cada furo (SP-01, SP-02…); os dados do boletim entram no painel, em «Dados "
                          "do furo…», digitados ou lidos do laudo em PDF. Enter volta ao Selecionar. " + ESC,
    "geotecnia.perfil_solo": "Selecione duas sondagens ou mais na planta (sem seleção, todas): o perfil liga as camadas "
                             "furo a furo, na ordem do primeiro ao último.",
    "geotecnia.cortina_estacas": "Clique os pontos do eixo das estacas (solo contido à esquerda do sentido); Enter ou o "
                                 "botão direito concluem, U desfaz o ponto. Tipologia, Ø e espaçamento no painel. " + ESC,
    "geotecnia.verificar": "Selecione um muro de arrimo na planta: a janela calcula a estabilidade e o "
                           "dimensionamento em cada etapa, com o arranjo adotado e os avisos. Com uma cortina de "
                           "estacas: a ficha, a armadura das estacas e as verificações por trecho.",
    "fundacoes.calcular_sapata": "Selecione uma sapata na planta: a janela pede os esforços por pilar e mostra o "
                                 "solo, a flexão, o cortante, a punção e os avisos.",
    "modelagem.laje": "Clique dentro de um vazio fechado por vigas e confirme (Enter); depois clique onde vai o título. "
                      "Fora de vazio, desenhe o contorno por cliques (C fecha). " + ESC,
    "modelagem.abertura": "Clique os cantos da abertura (C fecha o contorno) ou escolha a forma na barra da planta. " + ESC,
    "modelagem.furos": "Clique na viga, no centro do furo; a janela pede as medidas e a altura (H). " + ESC,
    "modelagem.inserir_eixo": "Clique o início e o fim do eixo; o nome segue o último. " + ESC,
    "desenho.linha": "Clique os pontos das linhas de construção (encadeadas); U desfaz o último segmento; Enter ou "
                     "botão direito conclui e volta ao Selecionar. " + ESC,
    "desenho.polilinha": "Clique os vértices; clicar no primeiro fecha; U desfaz o último; Enter ou botão direito "
                         "conclui e volta ao Selecionar. " + ESC,
    "ferramentas.medir": "Clique os dois pontos; a distância, DX, DY e o ângulo aparecem junto ao cursor. " + ESC,
    "ver.plotagem": "Mostra a planta como sai impressa (estado fôrmas do esquema de plotagem): fundo branco, sem "
                    "grade, cada parte na pena impressa do seu nível, sem edição. Ctrl+P de novo volta ao modelador.",
    "ver.verificacao": "Estado verificação do esquema de plotagem: mostra os nós e os eixos das vigas e os ícones de "
                       "apoio. Ctrl+Shift+V de novo volta ao modelador.",
    "ver.lado_a_lado": "Escolha as janelas do modelador lado a lado (planta, 3D, elevação). Dois cliques no vazio da "
                       "planta também trocam: só a planta, ou a planta com o 3D.",
}
# formas, textos e símbolos da aba Desenho: as frases de FORMAS_DESENHO e ANOTACOES_DESENHO da janela principal
# (as mesmas da barra de estado), passadas como `extras`


def dica(comando, extras: dict[str, str] | None = None) -> str:
    """A dica do comando: a escrita para ele, a das anotações (`extras`) ou a geral pelo tipo."""
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.dicas_em_construcao import DICAS_EM_CONSTRUCAO, DICAS_ETAPAS, DICAS_GERAIS
    texto = (DICAS.get(comando.id) or (extras or {}).get(comando.id) or DICAS_BOTOES.get(comando.id)
             or DICAS_GERAIS.get(comando.id) or DICAS_ETAPAS.get(comando.id) or DICAS_EM_CONSTRUCAO.get(comando.id))
    if texto:
        return texto
    # IU.5: comando sem explicação própria (o teste test_ajuda_f1_iu5 barra comando novo sem ela)
    onde = f" (em {comando.caminho})" if getattr(comando, "caminho", "") else ""
    if comando.id.startswith("etapa."):
        return f"Vai para a etapa {comando.rotulo}: a ribbon mostra as abas dela."
    return f"{comando.rotulo}{onde}."


def dica_rica(comando, atalho: str = "", extras: dict[str, str] | None = None) -> str:
    """Dica do botão (pedido do Eng. Rodrigo, 27/11/2026, «aprimore os ícones, botões e explicações»): o nome em
    negrito com o atalho, o que o comando faz e onde ele mora (etapa › aba › grupo), como no Revit e no Office."""
    from html import escape

    from estructo_ui.tema import CORES
    cinza = CORES.texto_secundario
    rotulo = escape(comando.rotulo.replace("\n", " "))
    tecla = f" <span style='color:{cinza}'>({escape(atalho)})</span>" if atalho else ""
    caminho = getattr(comando, "caminho", "")
    onde = f"<br><span style='color:{cinza}'>{escape(caminho)}</span>" if caminho else ""
    return (f"<p style='white-space:pre-wrap; max-width:360px'><b>{rotulo}</b>{tecla}<br>"
            f"{escape(dica(comando, extras))}{onde}</p>")
