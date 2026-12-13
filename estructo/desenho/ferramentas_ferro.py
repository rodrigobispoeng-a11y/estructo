"""Ferramentas do ferro no editor (P.3d3). Sem Qt.

Como as de `ferramentas_documento`: recebem os cliques com snap (m) e devolvem a diferença a executar.
- "Ferro reto": início e fim do eixo; os ganchos (`gancho_inicio`, `gancho_fim`: 90, 135, 180 ou None) voltam para a
  esquerda do sentido do clique (`lado`=1) ou para a direita (-1);
- "Estribo": dois cantos opostos das medidas EXTERNAS (o eixo fica ø/2 para dentro; ganchos de `gancho` graus no canto
  de cima à esquerda, `tipos_ferro.estribo_retangular`);
- "Grampo": as duas faces externas (o eixo começa ø/2 depois do primeiro clique), ganchos para a esquerda;
- "Ferro genérico": vértices do eixo, Enter conclui (C fecha, como estribo genérico sem ganchos);
- "Faixa": com um ferro selecionado, início e fim da faixa; o espaçamento é a opção `espacamento`.
Opções comuns: bitola (mm), aco, uso, pino, quantidade e marca (sem marca: a maior do documento mais 1).
"""
from __future__ import annotations

import copy
import dataclasses
import math
import re

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import insercao_face as ifc
from estructo.desenho import tipos_ferro as tf
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta, _Edicao, _ponto


def proxima_marca(doc: dd.DocumentoDesenho) -> int:
    marcas = [o.ferro.marca for o in doc.objetos if o.ferro is not None]
    return max(marcas, default=0) + 1


def marca_automatica(doc: dd.DocumentoDesenho, ferro) -> int:
    """Numeração automática ao inserir (pedido do Eng. Rodrigo, 22/11/2026): a marca do ferro igual que já está no
    desenho (mesma bitola, aço e forma, `comandos_documento._chave_do_ferro`), senão a seguinte à maior."""
    chave = cd._chave_do_ferro(ferro)
    igual = next((o.ferro.marca for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo
                  and cd._chave_do_ferro(o.ferro) == chave), None)
    return igual if igual is not None else proxima_marca(doc)


def _colocar(pontos, origem, angulo):
    """Leva os pontos locais (eixo x do gerador) para a origem e o ângulo do clique."""
    c, s = math.cos(angulo), math.sin(angulo)
    ox, oy = origem
    return [(ox + c * x - s * y, oy + s * x + c * y) for x, y in pontos]


class _FerroBase(Ferramenta):
    tipo = "generico"
    uso_padrao = "longitudinal"

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, bitola: float = 10.0, aco: str = "50A", uso: str | None = None,
                 pino: float | None = None, quantidade: int = 1, marca: int | None = None,
                 gancho_inicio: int | None = None, gancho_fim: int | None = None, lado: int = 1,
                 gancho: int = 135, espacamento: float = 0.15) -> None:
        super().__init__(nivel)
        self.bitola, self.aco, self.uso, self.pino = bitola, aco, uso or self.uso_padrao, pino
        self.quantidade, self.marca = quantidade, marca
        self.gancho_inicio, self.gancho_fim, self.lado, self.gancho = gancho_inicio, gancho_fim, lado, gancho
        self.espacamento = espacamento

    def _com_ganchos(self) -> bool:
        return self.gancho_inicio is not None or self.gancho_fim is not None

    def _ferro(self, doc, barra) -> fdz.Ferro:
        f = fdz.Ferro(pontos=list(barra.pontos), bitola=barra.bitola, aco=barra.aco, uso=barra.uso,
                      fechada=barra.fechada, pino=barra.pino, quantidade=self.quantidade,
                      marca=self.marca if self.marca is not None else 1, tipo=self.tipo,
                      ganchos_no_eixo=self._com_ganchos(), pontas_gancho=self._pontas())
        if self.marca is None:
            f.marca = marca_automatica(doc, f)
        # a descrição na hora (pedido do Eng. Rodrigo, 27/11/2026): no formato do TQS o ferro não escreve a chamada
        # (no detalhe ela é texto solto); o ferro novo traz a chamada e as medidas, que seguem as edições, como no
        # juntar (`_unificar`)
        f.cotas_trechos = fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS
        return f

    @staticmethod
    def _vertices(gancho) -> int:
        return 0 if gancho is None else (2 if gancho == 180 else 1)

    def _pontas(self) -> list:
        return [self._vertices(self.gancho_inicio), self._vertices(self.gancho_fim)]

    def _gerar(self, doc, gerar) -> cd.DiferencaDocumento:
        try:
            barra = gerar()
            ferro = self._ferro(doc, barra)
        except ValueError as erro:
            raise cd.ComandoRecusado(str(erro)) from None
        erros = fdz.validar_ferro(ferro)
        if erros:
            raise cd.ComandoRecusado("; ".join(erros))
        return self._criar(doc, dd.ObjetoDesenho(self.nivel, ferro=ferro))


class _FerroReto(_FerroBase):
    nome = "Ferro reto"
    tipo = "reto"
    pedidos = ("Início do ferro", "Fim do ferro")
    recusa_repetido = True

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos

        def gerar():
            barra = tf.reto(math.dist(a, b), self.bitola, self.aco, self.gancho_inicio, self.gancho_fim, self.lado,
                            self.uso, self.pino)
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            return tf.generico(_colocar(barra.pontos, a, ang), barra.bitola, barra.aco, barra.uso, pino=barra.pino)
        try:
            return self._gerar(doc, gerar)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


def croqui_do_estribo(doc, real: fdz.Ferro, x0: float, y0: float, w: float, h: float) -> fdz.Ferro:
    """O estribo `real` (medidas externas w × h, m) desenhado como o croqui padrão do escritório, com o canto de baixo
    à esquerda em (x0, y0): no pilar o `pilar_detalhe.croqui_estribo` (perna inclinada, ganchos de 7 cm ou 10φ, raio
    2,5φ); nos outros detalhes o croqui do estribo normal da viga. O C é o do estribo real (esquemático)."""
    import dataclasses
    c = fdz.comprimento_cm(real)
    if getattr(doc, "tipo", "") == "armadura_pilar":
        from estructo.aplicacoes import pilar_detalhe as pdt
        r, g = pdt.raio_dobra_cm(real.bitola) / 100.0, pdt.gancho_cm(real.bitola) / 100.0
        em_pe = h > w + 1e-9
        pts, arcos, _perna = pdt.croqui_estribo(max(w, h), min(w, h), r, g, em_pe=em_pe)
    else:
        from estructo.aplicacoes.viga_desenho import forma_estribo_normal
        pts, arcos = forma_estribo_normal(0.0, 0.0, w, h), None
    return dataclasses.replace(real, pontos=[(x0 + x, y0 + y) for x, y in pts], esquematico=True, comprimento_cm=c,
                               ganchos_no_eixo=False, pontas_gancho=[0, 0], fechada=False, arcos=arcos,
                               tipo="estribo", uso="estribo")


class _Estribo(_FerroBase):
    nome = "Estribo"

    def _com_ganchos(self) -> bool:
        return True

    def _pontas(self) -> list:
        return [self._vertices(self.gancho)] * 2
    tipo = "estribo"
    uso_padrao = "estribo"
    pedidos = ("Primeiro canto (face externa)", "Canto oposto")

    def previa(self, cursor):
        if not self.pontos:
            return []
        a, b = self.pontos[0], _ponto(cursor)
        return [Primitiva("Polilinha", [a, (b[0], a[1]), b, (a[0], b[1])], fechada=True)]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        (x0, y0), (x1, y1) = self.pontos
        xa, ya = min(x0, x1), min(y0, y1)

        w, h = abs(x1 - x0), abs(y1 - y0)
        try:
            e = tf.estribo_retangular(w, h, self.bitola, self.aco, self.gancho, self.pino)
            real = self._ferro(doc, tf.generico([(x + xa, y + ya) for x, y in e.pontos], e.bitola, e.aco, "estribo",
                                                pino=e.pino))
            # o formato padrão do escritório (pedido do Eng. Rodrigo, 24/11/2026): o croqui do estribo do elemento (no
            # pilar, a perna inclinada com os ganchos; nos outros, o da viga), com o C do estribo real
            ferro = croqui_do_estribo(doc, real, xa, ya, w, h)
        except ValueError as erro:
            self.pontos.pop()
            raise cd.ComandoRecusado(str(erro)) from None
        erros = fdz.validar_ferro(ferro)
        if erros:
            self.pontos.pop()
            raise cd.ComandoRecusado("; ".join(erros))
        return self._criar(doc, dd.ObjetoDesenho(self.nivel, ferro=ferro))


class _Grampo(_FerroBase):
    nome = "Grampo"

    def _com_ganchos(self) -> bool:
        return True

    def _pontas(self) -> list:
        return [self._vertices(self.gancho)] * 2
    tipo = "grampo"
    uso_padrao = "estribo"
    pedidos = ("Primeira face externa", "Segunda face externa")
    recusa_repetido = True

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        meio = self.bitola / 2000.0
        inicio = (a[0] + math.cos(ang) * meio, a[1] + math.sin(ang) * meio)

        def gerar():
            g = tf.grampo(math.dist(a, b), self.bitola, self.aco, self.gancho, self.pino)
            return tf.generico(_colocar(g.pontos, inicio, ang), g.bitola, g.aco, "estribo", pino=g.pino)
        try:
            return self._gerar(doc, gerar)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


class _FerroGenerico(_FerroBase):
    """Vértices do eixo; Enter conclui, C fecha. Pela face do elemento (pedido do Eng. Rodrigo, 22/11/2026): com o
    cursor perto de uma face do contorno, a prévia mostra a linha da face no cobrimento (pontilhada) e o clique cai
    sobre ela; o clique perto de outra face acrescenta a dobra no encontro das duas linhas (`insercao_face`)."""
    nome = "Ferro genérico"
    pedidos = ("Primeiro ponto do eixo (perto da face: no cobrimento)", "Próximo ponto (Enter conclui, C fecha)")
    recusa_repetido = True
    raio_face = 0.0                     # a vista diz quanto é «perto» (unidades do documento, pelo zoom)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.faces: list = []
        self.afastamento = 0.0
        self.linhas: list = []          # a linha de face de cada ponto (None = ponto livre)

    def preparar(self, doc) -> None:
        """As faces do elemento e o afastamento do eixo (c + φt + φ/2) no documento em que se vai desenhar."""
        self.faces = ifc.faces(doc)
        self.afastamento = ifc.afastamento(doc, self.bitola)

    def linha_perto(self, cursor):
        if not self.faces or self.raio_face <= 0:
            return None
        seg = ifc.face_perto(self.faces, cursor, self.raio_face)
        return None if seg is None else ifc.linha_da_face(seg, cursor, self.afastamento)

    def pontos_do_clique(self, cursor):
        """Os pontos que o clique em `cursor` acrescenta: o ponto sobre a linha da face e, antes dele, a dobra no
        encontro com a linha do ponto anterior (quando é outra face)."""
        cursor = _ponto(cursor)
        linha = self.linha_perto(cursor)
        if linha is None:
            return [cursor], None
        q = ifc.sobre_a_linha(linha, cursor)
        anterior = self.linhas[-1] if self.linhas else None
        if anterior is not None and self.pontos:
            canto = ifc.encontro(anterior, linha)
            if canto is not None and math.dist(canto, self.pontos[-1]) > 1e-9:
                return [canto, q], linha
        return [q], linha

    def clicar(self, doc, selecionados, ponto):
        novos, linha = self.pontos_do_clique(ponto)
        if self.pontos and math.dist(self.pontos[-1], novos[-1]) <= 1e-9:
            raise cd.ComandoRecusado("o ponto repete o anterior")
        for k, q in enumerate(novos):
            self.pontos.append(q)
            # o canto pertence às duas faces; o ponto seguinte continua pela face nova
            self.linhas.append(linha)
        return None

    def desfazer_ponto(self) -> None:
        if self.pontos:
            self.pontos.pop()
            self.linhas.pop()

    def previa(self, cursor):
        novos, linha = self.pontos_do_clique(cursor)
        saida = []
        if linha is not None:                          # a face no cobrimento, pontilhada, de ponta a ponta
            saida.append(Primitiva("Linha", [linha[0], linha[1]]))
        if self.pontos:
            saida.append(Primitiva("Polilinha", [*self.pontos, *novos]))
        return saida

    def _com_ganchos(self) -> bool:
        return not self._fechado and super()._com_ganchos()

    def _pontas(self) -> list:
        return [0, 0] if self._fechado else super()._pontas()

    _fechado = False

    def _ferro_generico(self, doc, fechada: bool):
        self._fechado = fechada
        self.pontos = ifc.sem_alinhados(self.pontos)
        if len(self.pontos) < (3 if fechada else 2):
            raise cd.ComandoRecusado(f"o ferro {'fechado ' if fechada else ''}precisa de "
                                     f"{3 if fechada else 2} pontos ou mais")
        gi, gf = (None, None) if fechada else (self.gancho_inicio, self.gancho_fim)
        dif = self._gerar(doc, lambda: tf.generico(self.pontos, self.bitola, self.aco, self.uso, fechada, self.pino,
                                                   gi, gf, self.lado))
        if any(linha is not None for linha in self.linhas) and not fechada:
            dif = self._com_copia_cotada(doc, dif)
        return dif

    def _com_copia_cotada(self, doc, dif):
        """Ferro inserido pela face: o desenhado fica como a vista na elevação e uma cópia VINCULADA, com as medidas
        dos trechos e a chamada, vai abaixo do elemento (barra na metade de baixo) ou acima (pedido do Eng. Rodrigo,
        22/11/2026). A cópia é a que conta na tabela; mexer numa leva a outra junto."""
        import copy as _copy
        (e,) = dif.criados
        vista = e.objeto
        ins = ifc.dados(doc)
        # o lado: o da face horizontal em que a barra foi encostada (de cima: a cópia vai acima; de baixo: abaixo)
        face_y = None
        for linha in self.linhas:
            if linha is None or abs(linha[0][1] - linha[1][1]) > 1e-9:
                continue
            yl = linha[0][1]
            cands = [s[0][1] for s in self.faces if abs(s[0][1] - s[1][1]) < 1e-9
                     and abs(abs(s[0][1] - yl) - self.afastamento) < 1e-6]
            if cands:
                face_y = min(cands, key=lambda y: abs(y - yl))
                abaixo = face_y < yl
                break
        if face_y is None:
            return dif
        pys = [y for _x, y in vista.ferro.pontos]
        folga = float(ins.get("folga_copia", 2.0 * doc.escala / 100.0))        # 2 cm de papel
        dy = (face_y - folga - max(pys)) if abaixo else (face_y + folga - min(pys))
        dy = _dy_livre(doc, vista.ferro.pontos, dy, -1.0 if abaixo else 1.0)
        copia = dd.ObjetoDesenho(int(ins.get("nivel_copia", vista.nivel)), ferro=_copy.deepcopy(vista.ferro))
        copia.ferro.pontos = [(x, y + dy) for x, y in vista.ferro.pontos]
        copia.ferro.cotas_trechos = True
        vista.ferro.cotas_trechos = False          # a descrição vai na cópia; a vista na elevação fica só a barra
        vista.ferro.vinculo = copia.id
        vista.nivel = int(ins.get("nivel_ferro", vista.nivel))
        return cd.criar(doc, [vista, copia])

    def concluir(self, doc):
        if not self.pontos:
            self.terminou = True
            return None
        return self._ferro_generico(doc, False)

    def fechar(self, doc):
        return self._ferro_generico(doc, True)


def _dy_livre(doc, pontos, dy: float, sentido: float) -> float:
    """Afasta a cópia cotada (de 0,9 cm de papel em 0,9 cm, como as filas das rebatidas da viga) até a caixa dela,
    com as medidas e a chamada, não cruzar outro ferro nem texto do desenho (até 30 passos)."""
    mm = doc.escala / 1000.0
    texto = 2.0 * mm                                   # altura do texto dos ferros (2 mm de papel)
    passo = 9.0 * mm
    xs = [x for x, _y in pontos]
    ys = [y for _x, y in pontos]
    obst = []
    for o in doc.objetos:
        if o.ferro is None and o.anotacao is None:
            continue
        c = dd.caixa_objeto(o)
        if c is None:
            continue
        if o.anotacao is not None and o.anotacao.tipo == "Texto":     # o texto ocupa a altura e o comprimento dele
            alt = (o.anotacao.altura_texto or 2.0) * mm
            larg = 0.8 * alt * len(o.anotacao.texto or "")
            c = (c[0] - larg / 2, c[1] - alt, c[2] + larg, c[3] + alt)
        obst.append(c)
    for _k in range(30):
        caixa = (min(xs) - texto, min(ys) + dy - 3 * texto, max(xs) + texto, max(ys) + dy + 3 * texto)
        if not any(caixa[0] < b[2] and b[0] < caixa[2] and caixa[1] < b[3] and b[1] < caixa[3] for b in obst):
            return dy
        dy += sentido * passo
    return dy


class _Faixa(_Edicao):
    """Com um ferro selecionado, a faixa dele; sem ferro selecionado, uma faixa VAZIA, desenhada como a linha de uma cota
    (pedido do Eng. Rodrigo, 23/11/2026 12h35), que recebe ferros por «Adicionar à faixa»."""
    nome = "Faixa"
    pedidos = ("Início da faixa", "Fim da faixa")
    de_edicao = False

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, espacamento: float = 0.15, **_outras) -> None:
        super().__init__(nivel)
        self.espacamento = espacamento

    def _planejar(self, doc, ids, a, b):
        ferros = [o for o in doc.objetos if o.id in set(ids) and o.ferro is not None]
        if len(ids) == 1 and len(ferros) == 1:
            cd._recusar_longitudinal_na_faixa(doc, ferros[0])          # viga e pilar: só estribo e grampo (23h21)
            return cd.editar_ferro(doc, ferros[0].id, faixa=[a, b, self.espacamento])
        if ids:
            raise cd.ComandoRecusado("Selecione um ferro só para a faixa (sem seleção: faixa vazia)")
        # no nível das faixas de distribuição, quando o documento tem (verde, como a faixa dos estribos)
        nivel = cd.NIVEL_DISTRIBUICAO if doc.nivel(cd.NIVEL_DISTRIBUICAO) is not None else self.nivel
        seta = cd._planta_de_laje(doc)          # como a faixa dos ferros da laje (23/11/2026; e o fundo da piscina)
        estribos = not seta and fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS      # viga e pilar (24/11/2026 22h42)
        return cd.criar(doc, cd.objetos_da_faixa_vazia(a, b, doc.escala, nivel, seta, estribos))


class _DuplicarFerro(_Edicao):
    """«Duplicar ferro» (pedido do Eng. Rodrigo, 23/11/2026 12h58): ponto base e destino, como o Copiar; a cópia ganha
    posição nova (N seguinte)."""
    nome = "Duplicar ferro"
    pedidos = ("Ponto base", "Ponto de destino")
    so_ferro = escolha_unica = True             # sem seleção, o clique no ferro o escolhe (24/11/2026 22h39)

    def previa(self, cursor):
        return [] if not self.pontos else super().previa(cursor)

    def _planejar(self, doc, ids, base, destino):
        return cd.duplicar_ferros(doc, ids, destino[0] - base[0], destino[1] - base[1])


class _MoverPonta(_Edicao):
    """«Mover ponta» (pedido do Eng. Rodrigo, 24/11/2026 22h50): clique perto da ponta do ferro e no ponto novo; como o
    grip, estica ou encurta no alinhamento e encaixa no cobrimento da borda perto, sem traspasse."""
    nome = "Mover ponta"
    # o texto do TQS V26 (VIFAP): depois da ponta, um valor em cm (estica/encurta) ou o ponto final
    pedidos = ("Ponta do ferro a mover", "Valor a esticar/encurtar (cm) ou ponto final")
    so_ferro = escolha_unica = True             # sem seleção, o clique no ferro o escolhe
    aceita_valor = True                         # número digitado depois do 1º clique (a vista chama `valor`)

    def valor(self, doc, selecionados, numero: float):
        """O número digitado (cm) depois da ponta: estica (+) ou encurta (−) a ponta, como no TQS."""
        if len(self.pontos) != 1:
            raise cd.ComandoRecusado("clique primeiro perto da ponta do ferro")
        from estructo.desenho import mover_ponta as mp
        dif = mp.mover_ponta_por(doc, self._um_ferro(doc, selecionados), self.pontos[0], float(numero) / 100.0)
        self.terminou = True
        return dif

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, fck=None, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.fck, self.ao_concluir = fck, ao_concluir

    def previa(self, cursor):
        return []

    @staticmethod
    def _um_ferro(doc, ids) -> str:
        ferros = [o.id for o in doc.objetos if o.id in set(ids) and o.ferro is not None]
        if len(ferros) != 1:
            raise cd.ComandoRecusado("escolha um ferro só")
        return ferros[0]

    def _planejar(self, doc, ids, ponta, destino):
        from estructo.desenho import mover_ponta as mp
        return mp.mover_ponta(doc, self._um_ferro(doc, ids), ponta, destino)


class _MoverFerro(_MoverPonta):
    """«Mover» ferro no ritual do TQS V26 (VIFM, levantamento de 28/11/2026): «Selec. o ferro (extrem.)», depois o
    valor a mover (cm) ou o ponto. O ferro inteiro anda no alinhamento dele, no sentido da extremidade clicada; com o
    ponto, a extremidade vai à projeção dele no alinhamento (`mover_ponta.mover_ferro_por` e `mover_ferro_ate`)."""
    nome = "Mover ferro"
    pedidos = ("Selecione o ferro (extremidade)", "Valor a mover (cm) ou ponto")

    def valor(self, doc, selecionados, numero: float):
        if len(self.pontos) != 1:
            raise cd.ComandoRecusado("clique primeiro perto da extremidade do ferro")
        from estructo.desenho import mover_ponta as mp
        dif = mp.mover_ferro_por(doc, self._um_ferro(doc, selecionados), self.pontos[0], float(numero) / 100.0)
        self.terminou = True
        return dif

    def _planejar(self, doc, ids, ponta, destino):
        from estructo.desenho import mover_ponta as mp
        return mp.mover_ferro_ate(doc, self._um_ferro(doc, ids), ponta, destino)


class _AlterarDobra(Ferramenta):
    """«Altera dobra» no ritual do TQS V26 (VIFAD, levantamento de 28/11/2026): «Selecione a extremidade do ferro», o
    pedido «Dobra ? [atual]» (número em cm ou Enter mantém) e «Dobra dupla ? [0]»; o último Enter aplica."""
    nome = "Alterar dobra"
    raio_face = 0.05
    aceita_valor = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **_outras) -> None:
        super().__init__(nivel)
        self.ident: str | None = None
        self.atual = 0.0
        self.medida: float | None = None

    @property
    def pedido(self) -> str:
        if self.ident is None:
            return "Selecione a extremidade do ferro"
        if self.medida is None:
            return f"Dobra (cm) ? [{self.atual:g}]"
        return "Dobra dupla (cm) ? [0]"

    def com_selecao(self, doc, selecionados):
        return None             # a extremidade sai do clique (a seleção diz o ferro, o clique diz a ponta)

    def clicar(self, doc, selecionados, ponto):
        from estructo.desenho import mover_ponta as mp
        if self.ident is not None:
            raise cd.ComandoRecusado("digite a medida da dobra (cm) ou Enter")
        p = _ponto(ponto)
        o = ferro_perto(doc, p, self.raio_face, por_texto=False)
        if o is None:
            raise cd.ComandoRecusado("clique perto da extremidade de um ferro")
        if o.ferro.fechada or fdz.e_estribo(o.ferro):
            raise cd.ComandoRecusado("estribo e ferro fechado não têm dobra de ponta")
        self.ident = o.id
        self.pontos.append(p)
        self.atual = round(mp.dobra_na_ponta(o.ferro, mp.ponta_mais_perto(o.ferro, p)), 1)
        return None

    def valor(self, doc, selecionados, numero: float):
        if self.medida is None:
            self.medida = float(numero)
            return None
        return self._aplicar(doc, float(numero))

    def concluir(self, doc):
        if self.ident is None:
            self.terminou = True
            return None
        if self.medida is None:          # Enter mantém a medida atual
            self.medida = self.atual
            return None
        return self._aplicar(doc, 0.0)

    def _aplicar(self, doc, dupla: float):
        from estructo.desenho import mover_ponta as mp
        self.terminou = True
        if self.medida == self.atual and dupla <= 0:
            return None
        return mp.alterar_dobra(doc, self.ident, self.pontos[0], self.medida, dupla)

    def desfazer_ponto(self) -> None:
        if self.medida is not None:
            self.medida = None
        else:
            self.ident, self.pontos = None, []

    def previa(self, cursor):
        return []

    def destacados(self, doc) -> list:
        o = next((x for x in doc.objetos if x.id == self.ident and x.ferro is not None), None)
        return [] if o is None else [Primitiva("Polilinha", [tuple(map(float, q)) for q in o.ferro.pontos])]


class _MoverPontaComTraspasse(_MoverPonta):
    """«Mover ponta com traspasse»: a ponta vai ao ponto clicado (projetado no alinhamento) mais o ℓ0t da bitola, do
    fck e da região de aderência (`mover_ponta.traspasse_do_ferro`); `ao_concluir(Traspasse)` diz o usado."""
    nome = "Mover ponta com traspasse"
    pedidos = ("Ponta do ferro a mover", "Ponto de referência (a ponta vai até ele mais o traspasse)")

    def _planejar(self, doc, ids, ponta, destino):
        from estructo.desenho import mover_ponta as mp
        dif, self.traspasse = mp.mover_ponta_com_traspasse(doc, self._um_ferro(doc, ids), ponta, destino, self.fck)
        return dif

    def _depois_do_clique(self, doc, selecionados):
        dif = super()._depois_do_clique(doc, selecionados)
        if self.terminou and self.ao_concluir is not None:
            self.ao_concluir(self.traspasse)
        return dif


class _AdicionarAFaixa(Ferramenta):
    """«Adicionar à faixa» (botão direito no ferro, pedido do Eng. Rodrigo, 23/11/2026): com o ferro selecionado, um
    clique na faixa vazia ou na faixa de outro ferro; o ferro passa a ela com o espaçamento que já tem."""
    nome = "Adicionar à faixa"
    pedidos = ("Clique na faixa (vazia ou de outro ferro)",)
    de_edicao = True
    so_ferro = escolha_unica = True             # sem seleção, o clique no ferro o escolhe (24/11/2026 22h39)
    RAIO_MM = 2.0

    def _depois_do_clique(self, doc, selecionados):
        ferros = [o.id for o in doc.objetos if o.id in set(selecionados) and o.ferro is not None]
        if len(ferros) != 1:
            self.pontos.pop()
            raise cd.ComandoRecusado("Selecione um ferro só para pôr na faixa")
        alvo = cd.faixa_perto(doc, self.pontos[-1], self.RAIO_MM * float(doc.escala) / 1000.0, fora=ferros)
        if alvo is None:
            self.pontos.pop()
            raise cd.ComandoRecusado("Clique numa faixa vazia ou na faixa de outro ferro")
        try:
            dif = cd.atribuir_faixa(doc, ferros[0], alvo)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise
        self.terminou = True
        return dif


class _TabelaFerros(Ferramenta):
    """P.3g2: um clique põe a tabela com o canto de cima à esquerda no ponto; o conteúdo sai dos ferros. Pedido do Eng.
    Rodrigo (23/11/2026, «tabela + resumo»): a tabela de ferros sai com o resumo de aço embaixo, como na prancha."""
    nome = "Tabela de ferros"
    tipo_tabela = "tabela_resumo"
    pedidos = ("Canto de cima à esquerda da tabela",)

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, elemento: str = "", **_outras) -> None:
        super().__init__(nivel)
        self.elemento = elemento

    def _depois_do_clique(self, doc, selecionados):
        from estructo.desenho.relacao_ferros import TabelaFerros
        t = TabelaFerros(tipo=self.tipo_tabela, origem=self.pontos[-1], elemento=self.elemento)
        return self._criar(doc, dd.ObjetoDesenho(self.nivel, tabela=t))


class _ResumoAco(_TabelaFerros):
    nome = "Resumo de aço"
    tipo_tabela = "resumo"
    pedidos = ("Canto de cima à esquerda do resumo",)


def _dist_segmento(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    m2 = dx * dx + dy * dy
    t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / m2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def ferro_perto(doc, ponto, raio: float, fora=(), por_texto: bool = True) -> dd.ObjetoDesenho | None:
    """O ferro cujo eixo passa a até `raio` do ponto (o mais perto), fora os de `fora` (ids); sem linha perto, o ferro
    cujo texto está sob o ponto (como no TQS)."""
    melhor = None
    for o in doc.objetos:
        if o.ferro is None or o.id in fora or len(o.ferro.pontos) < 2:
            continue
        pts = [tuple(map(float, q)) for q in o.ferro.pontos]
        d = min(_dist_segmento(ponto, a, b) for a, b in zip(pts, pts[1:]))
        if d <= raio and (melhor is None or d < melhor[0]):
            melhor = (d, o)
    if melhor is None and por_texto:
        return ferro_do_texto(doc, ponto, fora)
    return None if melhor is None else melhor[1]


def _no_texto(doc, t, ponto) -> bool:
    """O ponto cai no retângulo do texto (âncora no canto inferior esquerdo, girado pelo ângulo, linhas para baixo),
    com folga de 30 % da altura da letra."""
    from estructo.desenho.fonte_romans import largura_do_texto
    an = t.anotacao
    k = float(doc.escala) / 1000.0
    h = float(an.altura_texto) * k
    linhas = (an.texto or "").split("\n") or [""]
    w = max(largura_do_texto(l, float(an.altura_texto)) for l in linhas) * k
    ax, ay = map(float, an.pontos[0])
    c, s = math.cos(-float(an.angulo)), math.sin(-float(an.angulo))
    dx, dy = ponto[0] - ax, ponto[1] - ay
    u, v = dx * c - dy * s, dx * s + dy * c
    folga = 0.3 * h
    return -folga <= u <= w + folga and -(len(linhas) - 1) * 1.6 * h - folga <= v <= h + folga


def ferro_do_texto(doc, ponto, fora=()) -> dd.ObjetoDesenho | None:
    """O ferro cuja descrição (chamada «2 N1 ø 16 C=154», o «N1» solto, os valores dos trechos) está sob o ponto. No
    TQS V26 todo comando do editor aceita o clique no texto do ferro, não só na linha (levantamento de 28/11/2026,
    editor-vigas-tqs-v26/NOTAS.md)."""
    textos = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos
              and _no_texto(doc, o, ponto)]
    if not textos:
        return None
    ids = {o.id for o in textos}
    for o in doc.objetos:
        if o.ferro is None or o.id in fora or len(o.ferro.pontos) < 2:
            continue
        if any(t.id in ids for t in _textos_da_descricao(doc, o)):
            return o
    return None


def _ponto_no_ferro(f, ponto):
    """O ponto do eixo do ferro mais perto de `ponto`."""
    pts = [tuple(map(float, q)) for q in f.pontos]
    melhor = None
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        m2 = dx * dx + dy * dy
        t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((ponto[0] - a[0]) * dx + (ponto[1] - a[1]) * dy) / m2))
        q = (a[0] + t * dx, a[1] + t * dy)
        if melhor is None or math.dist(ponto, q) < math.dist(ponto, melhor):
            melhor = q
    return melhor


ESTILO_TAG_FERRO = "ferro"      # DesenhoPlanta.estilo da chamada que é a descrição de um ferro (linhas centradas)
# as chamadas que quebram a linha no duplo clique: a TAG do ferro e a tag inteligente (CD.2, linhas alinhadas pelo lado)
ESTILOS_TAG_QUEBRA = (ESTILO_TAG_FERRO, "tag")
NOME_NIVEL_TEXTOS_ARMACAO = "Textos de armação"


def texto_da_tag(doc, f) -> str:
    """A descrição completa do ferro, como a chamada dele no formato do documento («18 N2 ø 5 C/12 C=534»)."""
    formato = fdz.formato_dos_ferros(doc) or fdz.FORMATO_ESCRITORIO
    return fdz.texto_chamada(f, formato=formato)


class _TagFerro(Ferramenta):
    """«Tag do ferro» (pedido do Eng. Rodrigo, 23/11/2026 19h47): como o «Texto com chamada», mas o texto é a descrição
    do ferro e a seta nasce no próprio ferro. 1º clique no ferro (a ponta da seta vai ao ponto do eixo mais perto),
    2º clique onde vai a descrição. A tag entra no conjunto do ferro (o Delete leva junto)."""
    nome = "Tag do ferro"
    pedidos = ("Clique no ferro", "Onde vai a descrição")
    RAIO_MM = 3.0

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **_outras) -> None:
        super().__init__(nivel)
        self.ferro_id = ""

    def previa(self, cursor):
        if not self.pontos or self._texto_previa:
            return []
        return [Primitiva("Linha", [tuple(self.pontos[0]), (float(cursor[0]), float(cursor[1]))])]

    _texto_previa = ""

    def desenho_da_previa(self, doc, cursor):
        """13/12/2026: depois do clique no ferro, a descrição como vai ficar, presa ao cursor (`previa_chamada`)."""
        if len(self.pontos) != 1 or not self._texto_previa:
            return None
        from estructo.modelo.elementos import DesenhoPlanta
        return DesenhoPlanta(tipo="Chamada", pontos=[tuple(self.pontos[0]), (float(cursor[0]), float(cursor[1]))],
                             texto=self._texto_previa, estilo=ESTILO_TAG_FERRO,
                             altura_texto=fdz._altura("texto.corrente"))

    def desfazer_ponto(self) -> None:
        super().desfazer_ponto()
        self._texto_previa = ""

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            o = ferro_perto(doc, self.pontos[0], self.RAIO_MM * float(doc.escala) / 1000.0)
            if o is None:
                self.pontos.pop()
                raise cd.ComandoRecusado("Clique sobre um ferro")
            self.ferro_id = o.id
            self.pontos[0] = _ponto_no_ferro(o.ferro, self.pontos[0])
            self._texto_previa = texto_da_tag(doc, o.ferro)
            return None
        from estructo.modelo.elementos import DesenhoPlanta
        o = next((x for x in doc.objetos if x.id == self.ferro_id), None)
        if o is None:
            raise cd.ComandoRecusado("o ferro não existe mais")
        a, b = tuple(self.pontos[0]), tuple(self.pontos[1])
        if math.dist(a, b) <= 1e-9:
            self.pontos.pop()
            raise cd.ComandoRecusado("A descrição precisa ficar fora do ponto do ferro")
        nivel = next((n.numero for n in doc.niveis if n.nome == NOME_NIVEL_TEXTOS_ARMACAO and not n.travado),
                     self.nivel)
        tag = dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(
            tipo="Chamada", pontos=[a, b], texto=texto_da_tag(doc, o.ferro), estilo=ESTILO_TAG_FERRO,
            altura_texto=fdz._altura("texto.corrente"),
            vinculo=f"ferro|{doc.id}|{o.id}|{int(o.ferro.marca)}"),       # CD.4: tag viva (tag_inteligente.vinculo_ferro)
            conjunto=o.conjunto or f"N{int(o.ferro.marca)}")
        self.terminou = True
        return cd.criar(doc, [tag])


def quebrar_tag_no_ponto(doc, ident: str, ponto) -> "cd.DiferencaDocumento":
    """Dois cliques num trecho da descrição da tag do ferro (pedido do Eng. Rodrigo, 23/11/2026 19h48): o que está à
    direita do clique desce para a linha de baixo, centrado. A quebra cai no espaço entre palavras mais perto do
    clique; clicar na 2ª linha junta as linhas de novo."""
    from estructo.desenho.fonte_romans import largura_do_texto
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None or o.anotacao is None or o.anotacao.tipo != "Chamada" or o.anotacao.estilo not in ESTILOS_TAG_QUEBRA:
        raise cd.ComandoRecusado("dois cliques na descrição de uma tag de ferro")
    an = o.anotacao
    linhas = (an.texto or "").split("\n")
    if len(linhas) > 1:
        return cd.editar_anotacao(doc, ident, texto=" ".join(linhas))
    texto = linhas[0]
    mm = float(doc.escala) / 1000.0
    alt = float(an.altura_texto)
    inicio, fim = x_do_texto_da_tag(an, mm)
    w = largura_do_texto(texto, alt) * mm
    lado = 1.0 if an.pontos[-1][0] >= an.pontos[-2][0] else -1.0
    x0 = inicio if lado > 0 else inicio - w
    pos = float(ponto[0]) - x0                         # metros a partir do começo do texto
    espacos = [k for k, c in enumerate(texto) if c == " "]
    if not espacos:
        raise cd.ComandoRecusado("a descrição não tem onde quebrar")
    k = min(espacos, key=lambda i: abs(largura_do_texto(texto[:i], alt) * mm - pos))
    return cd.editar_anotacao(doc, ident, texto=texto[:k].rstrip() + "\n" + texto[k + 1:].lstrip())


# patamar e folga até o texto da chamada, mm de papel: os mesmos da tela (estructo_ui/desenho2d/anotacoes.py,
# CHAMADA_MM; um teste confere)
PATAMAR_CHAMADA_MM, FOLGA_CHAMADA_MM = 2.0, 1.0


def x_do_texto_da_tag(an, mm: float) -> tuple[float, float]:
    """(x do começo do texto do lado da seta, y) da chamada: o fim do patamar mais a folga."""
    (ax, _ay), (bx, by) = an.pontos[-2], an.pontos[-1]      # com dobras (DT.2c), o último trecho dá o lado
    lado = 1.0 if bx >= ax else -1.0
    return bx + lado * (PATAMAR_CHAMADA_MM + FOLGA_CHAMADA_MM) * mm, by


def categoria_do_ferro(doc, ferro) -> str:
    """A categoria do ferro para juntar e agrupar (pedido do Eng. Rodrigo, 23/11/2026: «qualquer tipo de ferro pode ser
    juntado, desde que seja da mesma categoria: negativo com negativo e positivo com positivo»): o uso do ferro e, na
    elevação da viga, a face (o trecho reto mais longo acima do topo é negativo; abaixo, positivo)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    # estribo e grampo são de outra camada que a barra longitudinal (Eng. Rodrigo, 24/11/2026 23h11: «não deve ser
    # possível juntar, agrupar, etc. ferro longitudinal com estribo»); na viga o croqui do estribo vem com uso
    # «longitudinal», então vale o tipo e a faixa de estribos
    from estructo.desenho import pecas_do_ferro as pf
    if ferro.tipo in ("estribo", "grampo") or ferro.fechada or pf.e_faixa_de_estribos(ferro):
        return "grampo" if ferro.tipo == "grampo" else "estribo"
    cat = str(ferro.uso or "")
    topo = ap.get("elevacao_topo")
    if topo is not None and len(ferro.pontos) >= 2:
        pts = [tuple(map(float, q)) for q in ferro.pontos]
        i = _trecho_mais_longo(pts)
        cat += "|negativo" if (pts[i][1] + pts[i + 1][1]) / 2 > float(topo) else "|positivo"
    return cat


def _trecho_mais_longo(pts) -> int:
    comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    return max(range(len(comp)), key=lambda k: (comp[k], -abs(k - (len(comp) - 1) / 2)))


def juntar_formas(fa, fb):
    """A forma do ferro junto de `fa` e `fb`, quaisquer que sejam as dobras e o alinhamento (pedido do Eng. Rodrigo,
    23/11/2026): o trecho reto mais longo de cada um é o corpo; o corpo novo fica no alinhamento do primeiro (`fa`), do
    começo do corpo que começa antes ao fim do que termina depois; as dobras do começo vêm do ferro que começa antes e
    as do fim, do que termina depois, levadas na perpendicular até o alinhamento novo. Devolve (pontos, pontas_gancho)
    ou levanta ValueError (corpos em direções diferentes, ferro fechado)."""
    if fa.fechada or fb.fechada:
        raise ValueError("estribo fechado não se junta")
    pa = [tuple(map(float, q)) for q in fa.pontos]
    pb = [tuple(map(float, q)) for q in fb.pontos]
    if len(pa) < 2 or len(pb) < 2:
        raise ValueError("ferro sem trecho")
    ia = _trecho_mais_longo(pa)
    a0, a1 = pa[ia], pa[ia + 1]
    la = math.dist(a0, a1)
    u = ((a1[0] - a0[0]) / la, (a1[1] - a0[1]) / la)
    pg_a, pg_b = list(fa.pontas_gancho or [0, 0]), list(fb.pontas_gancho or [0, 0])
    ib = _trecho_mais_longo(pb)
    vb = (pb[ib + 1][0] - pb[ib][0], pb[ib + 1][1] - pb[ib][1])
    mb = math.hypot(*vb)
    if abs(u[0] * vb[1] - u[1] * vb[0]) > 1e-6 * mb:
        raise ValueError("os dois ferros precisam ter o trecho reto na mesma direção")
    if u[0] * vb[0] + u[1] * vb[1] < 0:                  # o outro desenhado ao contrário: vira
        pb, pg_b = pb[::-1], pg_b[::-1]
        ib = len(pb) - 2 - ib

    def t(p):
        return (p[0] - a0[0]) * u[0] + (p[1] - a0[1]) * u[1]

    def n(p):
        return (p[0] - a0[0]) * -u[1] + (p[1] - a0[1]) * u[0]
    pecas = [(pa, ia, pg_a), (pb, ib, pg_b)]
    ini = min(pecas, key=lambda x: t(x[0][x[1]]))          # empate: o primeiro clicado
    fim = max(pecas[::-1], key=lambda x: t(x[0][x[1] + 1]))

    def levado(pts, k):                                     # na perpendicular, do alinhamento dele ao do primeiro
        d = -n(pts[k])
        return [(p[0] - u[1] * d, p[1] + u[0] * d) for p in pts]
    comeco = levado(ini[0], ini[1])[: ini[1] + 1]
    final = levado(fim[0], fim[1] + 1)[fim[1] + 1:]
    return comeco + final, [int(ini[2][0]), int(fim[2][1])]


TEXTO_PERTO_MM = 8.0       # mm de papel: o texto do conjunto até essa distância do croqui é a descrição dele


def _textos_da_descricao(doc, obj) -> list:
    """Os textos soltos que descrevem o ferro `obj` no croqui (chamada «2 N1 ø 16 C=154» e os valores dos trechos): os
    do conjunto dele perto do eixo; num documento sem conjunto (gravado antes de 23/11/2026), as palavras da linha que
    tem «N<marca>» perto do eixo."""
    f = obj.ferro
    caixa = fdz.caixa(f)
    if caixa is None:
        return []
    folga = TEXTO_PERTO_MM * float(doc.escala) / 1000.0
    x0, y0, x1, y1 = caixa[0] - folga, caixa[1] - folga, caixa[2] + folga, caixa[3] + folga

    def perto(o):
        p = o.anotacao.pontos[0]
        return x0 <= float(p[0]) <= x1 and y0 <= float(p[1]) <= y1
    textos = [o for o in doc.objetos if o.id != obj.id and o.anotacao is not None and o.anotacao.tipo == "Texto"
              and o.anotacao.pontos and perto(o)]
    chaves = cd.chaves_do_conjunto(obj)
    if chaves:
        return [o for o in textos if cd.chaves_do_conjunto(o) and cd.chaves_do_conjunto(o) <= chaves]
    marca = f"N{f.marca}"
    saida = []
    for t in textos:
        if t.anotacao.texto.strip() != marca or cd.chaves_do_conjunto(t):
            continue
        base = float(t.anotacao.pontos[0][1])
        saida += [o for o in textos if not cd.chaves_do_conjunto(o) and abs(float(o.anotacao.pontos[0][1]) - base)
                  < 1e-6 and abs(float(o.anotacao.pontos[0][0]) - float(t.anotacao.pontos[0][0])) < 2 * folga]
    return list({id(o): o for o in saida}.values())


def _resto_das_chamadas(doc, textos: dict, a, b) -> dict:
    """As linhas empilhadas das chamadas achadas (`comandos_documento.bloco_do_texto`: a 2ª linha «C=163») do mesmo
    conjunto, e, no documento sem conjunto, os valores dos trechos (número puro) encostados em `a` ou `b` e mais perto
    deles que de outro ferro."""
    por_id = {o.id: o for o in doc.objetos}
    chaves = cd.chaves_do_conjunto(a) | cd.chaves_do_conjunto(b)
    saida = {}
    for k in list(textos):
        for j in cd.bloco_do_texto(doc, k):
            o = por_id[j]
            cj = cd.chaves_do_conjunto(o)
            if j not in textos and ((chaves and cj and cj <= chaves) or (not chaves and not cj)):
                saida[j] = o
    if chaves:
        return saida
    perto = TEXTO_PERTO_MM * float(doc.escala) / 1000.0 / 4.0          # 2 mm de papel: o valor em cima da barra
    ferros = [o for o in doc.objetos if o.ferro is not None]
    for o in doc.objetos:
        an = o.anotacao
        if (an is None or an.tipo != "Texto" or not an.pontos or not (an.texto or "").strip().isdigit()
                or cd.chaves_do_conjunto(o) or o.id in textos):
            continue
        d = {f.id: cd._dist_ao_ferro(o, f.ferro) for f in ferros}
        if min(d[a.id], d[b.id]) <= perto and min(d[a.id], d[b.id]) <= min(d.values()):
            saida[o.id] = o
    return saida


def _unificar(doc, a, b, novo) -> tuple[list, list, list]:
    """Juntar/agrupar/unir (pedido do Eng. Rodrigo, 23/11/2026): o ferro novo é um só, com UMA descrição centrada nele
    com as propriedades novas. Devolve (objeto `a` depois, alterados extras, apagados extras):
    - os textos soltos que descreviam `a` e `b` no croqui saem;
    - no formato do TQS (viga, pilar), em que o ferro não escreve a própria chamada, o ferro passa a trazer a chamada
      numa linha, centrada no trecho reto mais longo, e as medidas dos trechos (`Ferro.cotas_trechos`), que seguem
      as edições;
    - o conjunto de `b` (elevação, corte) passa a ser o de `a`: apagar o ferro novo leva os dois."""
    depois = copy.deepcopy(a)
    depois.ferro = novo
    if fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS:
        depois.ferro.cotas_trechos = True
    ka, kb = cd.chaves_do_conjunto(a), cd.chaves_do_conjunto(b)
    alvo = sorted(ka) or sorted(kb)
    if not ka and kb:
        depois.conjunto = cd.chave_conjunto(*alvo)
    textos = {o.id: o for o in _textos_da_descricao(doc, a) + _textos_da_descricao(doc, b)}
    # pedido do Eng. Rodrigo (24/11/2026: «mesclar ou juntar dois ferros ainda está deixando resquícios»): a chamada
    # inteira sai (a 2ª linha «C=163» fica a mais de 8 mm da barra), as cotas das pontas que deixam de ser pontas saem,
    # e o ferro novo vai para uma fila livre, levando as cotas das pontas que ficam
    textos.update(_resto_das_chamadas(doc, textos, a, b))
    from estructo.desenho import pecas_do_ferro as pf
    corpo = pf.corpo(depois.ferro)
    pontas_novas = (corpo[0], corpo[1]) if corpo is not None else ()
    ficam, sai = [], set()
    for o in (a, b):
        for cota in pf.cotas_das_pontas(doc, o):
            if any(math.dist(cota.ponta, p) < 1e-6 for p in pontas_novas):
                ficam.append(cota)
            else:
                sai |= set(cota.todas(doc))
    guardados = {k for c in ficam for k in c.ids}
    textos = {k: o for k, o in textos.items() if k not in guardados}
    for k in sai - guardados:
        textos.setdefault(k, next(o for o in doc.objetos if o.id == k))
    por_id = {o.id: o for o in doc.objetos}
    novos: dict = {}                     # id → objeto depois (as cotas que andam com a fila e o conjunto novo)
    sem_b = dataclasses.replace(doc, objetos=[o for o in doc.objetos if o.id not in (b.id, a.id)])
    desvio = cd._fora_do_alinhamento(sem_b, a.id, depois.ferro)
    if desvio != (0.0, 0.0):
        cd._deslocar_ferro(depois.ferro, desvio)
        for cota in ficam:
            mexidas, _sai = pf.acompanhar_cota(doc, cota, (cota.ponta[0] + desvio[0], cota.ponta[1] + desvio[1]))
            novos.update({k: n for k, n in mexidas.items() if k not in textos})
    apagados = [cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in textos]
    if kb and alvo and set(alvo) != kb:
        for o in doc.objetos:
            if o.id in (a.id, b.id) or o.id in textos or not (ch := cd.chaves_do_conjunto(o)) & kb:
                continue
            n = copy.deepcopy(novos.get(o.id, o))
            n.conjunto = cd.chave_conjunto(*sorted((ch - kb) | set(alvo)))
            if n.anotacao is not None and n.anotacao.texto and b.ferro.marca != a.ferro.marca:
                # a chamada que fica (a da seção do pilar, «4 N3 ø 12.5») passa a dizer a posição do ferro novo
                n.anotacao.texto = re.sub(rf"\bN{int(b.ferro.marca)}\b", f"N{int(a.ferro.marca)}", n.anotacao.texto)
            novos[o.id] = n
    alterados = [cd.EntradaDocumento(k, antes=copy.deepcopy(por_id[k]), depois=n) for k, n in novos.items()]
    return depois, alterados, apagados


def _dois_ferros_diferentes(ida: str, idb: str) -> None:
    """Juntar ou unir um ferro com ele mesmo apagava o ferro e o alterava na mesma diferença, que o editor não aplica
    (achado pela varredura automática do editor, 27/11/2026; a ferramenta de clique já pulava o ferro escolhido, mas o
    comando chamado direto, pela seleção ou pelo controle por IA, não)."""
    if ida == idb:
        raise cd.ComandoRecusado("escolha dois ferros diferentes")


def juntar_no_documento(doc, ida: str, idb: str, somar: bool) -> cd.DiferencaDocumento:
    """Juntar (somar=True) ou agrupar dois ferros da mesma categoria (`categoria_do_ferro`) de um documento sem cálculo
    por trás: um ferro só com a forma de `juntar_formas` e a maior bitola; a quantidade é a soma (juntar) ou a do
    primeiro (agrupar)."""
    import copy
    _dois_ferros_diferentes(ida, idb)
    a, b = (next(o for o in doc.objetos if o.id == i) for i in (ida, idb))
    fa, fb = a.ferro, b.ferro
    if categoria_do_ferro(doc, fa) != categoria_do_ferro(doc, fb):
        raise cd.ComandoRecusado("só se juntam ferros da mesma categoria (negativo com negativo, positivo com positivo)")
    try:
        pontos, pontas = juntar_formas(fa, fb)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    maior = fb if fb.bitola > fa.bitola else fa         # a bitola maior vem com o aço dela (ø 6.3 é do 50A, não do 60A)
    novo = dataclasses.replace(fa, pontos=pontos, bitola=maior.bitola, aco=maior.aco, comprimento_cm=None,
                               quantidade=fa.quantidade + fb.quantidade if somar else fa.quantidade,
                               pontas_gancho=pontas if fa.ganchos_no_eixo and fb.ganchos_no_eixo else [0, 0],
                               ganchos_no_eixo=bool(fa.ganchos_no_eixo and fb.ganchos_no_eixo),
                               arcos=[] if fa.arcos == [] and fb.arcos == [] else None, meio_chamada=None,
                               meio_reta=None, chamada=None)
    depois, alterados, apagados = _unificar(doc, a, b, novo)
    return cd.DiferencaDocumento("Juntar ferros" if somar else "Agrupar ferros", doc.id,
                                 alterados=(cd.EntradaDocumento(a.id, antes=copy.deepcopy(a), depois=depois),
                                            *alterados),
                                 apagados=tuple(sorted([cd.EntradaDocumento(b.id, doc.objetos.index(b), b), *apagados],
                                                       key=lambda e: e.indice)))


class _JuntarFerros(Ferramenta):
    """«Juntar ferros» (pedido do Eng. Rodrigo, 23/11/2026): clique no primeiro e no segundo ferro, Enter ou botão
    direito juntam: a geometria dos dois e a soma das quantidades, sempre na bitola maior. Num detalhe calculado
    (`ao_concluir`), quem abriu o editor refaz a armação e o desenho (elevação, croquis e cortes)."""
    nome = "Juntar ferros"
    pedidos = ("Primeiro ferro a juntar", "Segundo ferro", "Enter ou botão direito para juntar")
    somar = True
    raio_face = 0.05
    so_mesma_categoria = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir
        self.ids: list[str] = []

    @property
    def pedido(self) -> str:
        return self.pedidos[min(len(self.ids), 2)]

    def clicar(self, doc, selecionados, ponto):
        o = ferro_perto(doc, _ponto(ponto), self.raio_face, fora=self.ids)
        if o is None:
            raise cd.ComandoRecusado("clique sobre um ferro")
        if self.ids and self.so_mesma_categoria:
            primeiro = next((x for x in doc.objetos if x.id == self.ids[0]), None)
            if primeiro is not None and categoria_do_ferro(doc, primeiro.ferro) != categoria_do_ferro(doc, o.ferro):
                raise cd.ComandoRecusado("escolha um ferro da mesma categoria (negativo com negativo, positivo com "
                                         "positivo)")
        if len(self.ids) >= 2:
            self.ids[1] = o.id
        else:
            self.ids.append(o.id)
        return None

    def desfazer_ponto(self) -> None:
        if self.ids:
            self.ids.pop()

    def com_selecao(self, doc, selecionados):
        """Ferros já selecionados antes do botão (pedido do Eng. Rodrigo, 24/11/2026 22h39: a ordem não importa): o
        primeiro e o segundo ferro saem da seleção; com os dois, o comando conclui na hora."""
        por_id = {o.id: o for o in doc.objetos}
        ferros = [i for i in selecionados if i in por_id and por_id[i].ferro is not None][:2]
        if len(ferros) == 2 and self.so_mesma_categoria and (categoria_do_ferro(doc, por_id[ferros[0]].ferro)
                                                             != categoria_do_ferro(doc, por_id[ferros[1]].ferro)):
            raise cd.ComandoRecusado("escolha ferros da mesma categoria (negativo com negativo, positivo com "
                                     "positivo)")
        self.ids = ferros
        return self.concluir(doc) if len(ferros) == 2 else None

    def previa(self, cursor):
        return []

    def escolhidos(self, doc) -> list:
        return [next(o for o in doc.objetos if o.id == i) for i in self.ids if any(o.id == i for o in doc.objetos)]

    def destacados(self, doc) -> list:
        """O eixo dos ferros já clicados, para a vista realçar (pedido do Eng. Rodrigo, 23/11/2026)."""
        return [Primitiva("Polilinha", [tuple(map(float, q)) for q in o.ferro.pontos]) for o in self.escolhidos(doc)
                if o.ferro is not None and len(o.ferro.pontos) >= 2]

    def concluir(self, doc):
        if len(self.ids) < 2:
            self.terminou = True
            return None
        self.terminou = True
        if self.ao_concluir is not None:
            self.ao_concluir("juntar" if self.somar else "agrupar", list(self.ids))
            return None
        return cd.com_marcas_compactas(doc, juntar_no_documento(doc, self.ids[0], self.ids[1], self.somar))


class _AgruparFerros(_JuntarFerros):
    """«Agrupar» (pedido do Eng. Rodrigo, 23/11/2026): como o juntar, mas fica a quantidade do primeiro ferro clicado
    (a bitola é a maior das duas)."""
    nome = "Agrupar ferros"
    pedidos = ("Primeiro ferro a agrupar", "Segundo ferro", "Enter ou botão direito para agrupar")
    somar = False


def dividir_no_documento(doc, ident: str, ponto, traspasse_m: float | None = None) -> cd.DiferencaDocumento:
    """«Dividir ferro» (lajes, 22/11/2026): o ferro vira dois no ponto, com o traspasse (`lajes.ferro_laje.dividir`)."""
    import copy

    from estructo.lajes import ferro_laje as fl
    o = next(x for x in doc.objetos if x.id == ident)
    t = fl.traspasse_padrao_m(o.ferro.bitola) if traspasse_m is None else traspasse_m
    marca = max((x.ferro.marca for x in doc.objetos if x.ferro is not None), default=0) + 1
    try:
        fe, fdir = fl.dividir(o.ferro, ponto, t, marca)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    depois = copy.deepcopy(o)
    depois.ferro = fe
    novo = dd.ObjetoDesenho(o.nivel, ferro=fdir)
    return cd.DiferencaDocumento(f"Dividir N{o.ferro.marca}", doc.id,
                                 criados=(cd.EntradaDocumento(novo.id, doc.objetos.index(o) + 1, novo),),
                                 alterados=(cd.EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois),))


def quebrar_no_documento(doc, ident: str, ponto, traspasse_m: float | None = None) -> cd.DiferencaDocumento:
    """«Quebrar ferro» (pedido do Eng. Rodrigo, 24/11/2026): o ferro vira dois no ponto clicado do trecho reto, com o
    traspasse automático (40φ, `lajes.ferro_laje.traspasse_padrao_m`, D-517); a parte da direita ganha a próxima
    posição. Nos detalhes do formato do TQS (viga, pilar), a chamada solta do ferro inteiro sai e cada parte escreve a
    própria chamada e as medidas dos trechos; na viga, a parte nova vai para uma fila livre (não sobrepõe a outra no
    traspasse)."""
    import copy
    o = next((x for x in doc.objetos if x.id == ident and x.ferro is not None), None)
    if o is None:
        raise cd.ComandoRecusado("clique sobre um ferro")
    if fdz.e_estribo(o.ferro) or o.ferro.fechada:
        raise cd.ComandoRecusado("estribo e ferro fechado não se quebram")
    base = dividir_no_documento(doc, ident, ponto, traspasse_m)
    (esq,) = [e for e in base.alterados if e.id == ident]
    (cri,) = base.criados
    novo = copy.deepcopy(cri.objeto)
    novo.conjunto = cd.chave_conjunto(f"N{novo.ferro.marca}") if o.conjunto else ""
    depois = copy.deepcopy(esq.depois)
    apagados = []
    if fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS:
        depois.ferro.cotas_trechos = True
        novo.ferro.cotas_trechos = True
        textos = {x.id: x for x in _textos_da_descricao(doc, o)}
        textos.update(_resto_das_chamadas(doc, textos, o, o))
        apagados = [cd.EntradaDocumento(x.id, k, x) for k, x in enumerate(doc.objetos) if x.id in textos]
        sem = dataclasses.replace(doc, objetos=[depois if x.id == ident else x for x in doc.objetos
                                                if x.id not in textos])
        desvio = cd._fora_do_alinhamento(sem, novo.id, novo.ferro)
    else:
        desvio = (0.0, 0.0)
    if desvio == (0.0, 0.0):
        # fora das filas da viga (pilar e os outros detalhes): a parte nova vai uma fila para o lado, para o
        # traspasse não ficar uma barra sobre a outra (pedido do Eng. Rodrigo, 24/11/2026: «deve haver uma defasagem
        # automática no alinhamento das barras»); em pé, para a direita (como o lance de cima no pilar), deitada,
        # para baixo
        c = cd._corpo(novo.ferro)
        if c is not None:
            u = c[2]
            passo = cd.PASSO_FILA_MM * float(doc.escala) / 1000.0
            desvio = (passo, 0.0) if abs(u[1]) > abs(u[0]) else (0.0, -passo)
    if desvio != (0.0, 0.0):
        cd._deslocar_ferro(novo.ferro, desvio)
    return cd.DiferencaDocumento(f"Quebrar N{o.ferro.marca}", doc.id,
                                 criados=(cd.EntradaDocumento(novo.id, cri.indice, novo),),
                                 alterados=(cd.EntradaDocumento(ident, antes=copy.deepcopy(o), depois=depois),),
                                 apagados=tuple(apagados))


def unir_no_documento(doc, ida: str, idb: str) -> cd.DiferencaDocumento:
    """«Unir ferros» (lajes, 22/11/2026): dois ferros alinhados viram um, com as dobras de fora."""
    import copy

    from estructo.lajes import ferro_laje as fl
    _dois_ferros_diferentes(ida, idb)
    a, b = (next(o for o in doc.objetos if o.id == i) for i in (ida, idb))
    try:
        novo = fl.unir(a.ferro, b.ferro)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    depois, alterados, apagados = _unificar(doc, a, b, novo)
    return cd.DiferencaDocumento("Unir ferros", doc.id,
                                 alterados=(cd.EntradaDocumento(a.id, antes=copy.deepcopy(a), depois=depois),
                                            *alterados),
                                 apagados=tuple(sorted([cd.EntradaDocumento(b.id, doc.objetos.index(b), b), *apagados],
                                                       key=lambda e: e.indice)))


class _DividirFerro(Ferramenta):
    """«Dividir ferro»: clique no ponto do trecho reto; o traspasse é 40φ (D-517)."""
    nome = "Dividir ferro"
    pedidos = ("Ponto da divisão sobre o ferro",)
    raio_face = 0.05

    def clicar(self, doc, selecionados, ponto):
        p = _ponto(ponto)
        o = ferro_perto(doc, p, self.raio_face)
        if o is None:
            raise cd.ComandoRecusado("clique sobre um ferro")
        self.terminou = True
        return dividir_no_documento(doc, o.id, p)

    def previa(self, cursor):
        return []


class _QuebrarFerro(Ferramenta):
    """«Quebrar ferro» no ritual do TQS V26 (VIFQ, levantamento de 28/11/2026): «Selecione o ferro» (clique na linha
    ou no texto; o ferro acende), Enter, «Selec. ponto para quebrar». O traspasse vem do campo «Traspasse» do editor
    (cm); vazio, o automático de 40φ (D-517). Com o ferro já selecionado, pede só o ponto."""
    nome = "Quebrar ferro"
    pedidos = ("Selecione o ferro a quebrar (linha ou texto)", "Enter para confirmar o ferro",
               "Selec. ponto para quebrar")
    raio_face = 0.05

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, traspasse_cm: float | None = None, **_outras) -> None:
        super().__init__(nivel)
        self.traspasse_cm = traspasse_cm
        self.ident: str | None = None
        self.confirmado = False

    @property
    def pedido(self) -> str:
        return self.pedidos[0 if self.ident is None else 2 if self.confirmado else 1]

    def com_selecao(self, doc, selecionados):
        ferros = [o.id for o in doc.objetos if o.id in set(selecionados) and o.ferro is not None]
        if ferros:
            self.ident, self.confirmado = ferros[0], True
        return None

    def clicar(self, doc, selecionados, ponto):
        p = _ponto(ponto)
        if self.ident is None or not self.confirmado:
            o = ferro_perto(doc, p, self.raio_face)
            if o is None:
                raise cd.ComandoRecusado("clique sobre um ferro (na linha ou no texto)")
            self.ident = o.id
            return None
        o = next((x for x in doc.objetos if x.id == self.ident), None)
        if o is None:
            raise cd.ComandoRecusado("o ferro escolhido não existe mais")
        self.terminou = True
        t = None if self.traspasse_cm in (None, 0) else float(self.traspasse_cm) / 100.0
        return quebrar_no_documento(doc, o.id, _ponto_no_ferro(o.ferro, p), traspasse_m=t)

    def concluir(self, doc):
        """Enter: confirma o ferro aceso; sem ferro, desiste."""
        if self.ident is not None and not self.confirmado:
            self.confirmado = True
            return None
        self.terminou = True
        return None

    def desfazer_ponto(self) -> None:
        if self.confirmado:
            self.confirmado = False
        else:
            self.ident = None

    def previa(self, cursor):
        return []

    def destacados(self, doc) -> list:
        o = next((x for x in doc.objetos if x.id == self.ident and x.ferro is not None), None)
        return [] if o is None else [Primitiva("Polilinha", [tuple(map(float, q)) for q in o.ferro.pontos])]


class _UnirFerros(_JuntarFerros):
    """«Unir ferros»: o primeiro e o segundo ferro alinhados, Enter ou botão direito unem."""
    nome = "Unir ferros"
    pedidos = ("Primeiro ferro a unir", "Segundo ferro", "Enter ou botão direito para unir")

    def concluir(self, doc):
        self.terminou = True
        if len(self.ids) < 2:
            return None
        return unir_no_documento(doc, self.ids[0], self.ids[1])


def propriedades_do_ferro(f) -> dict:
    """«Ler ferro»: as propriedades que o próximo ferro herda (bitola, aço e espaçamento da faixa ou da chamada)."""
    saida = {"bitola": float(f.bitola), "aco": f.aco}
    esp = f.faixa[2] if f.faixa and len(f.faixa) > 2 else getattr(f, "espacamento_chamada", None)
    if esp:
        saida["espacamento"] = float(esp)
    return saida


class _LerFerro(Ferramenta):
    """«Ler ferro» (pedido do Eng. Rodrigo, 23/11/2026): um clique sobre um ferro existente guarda a bitola, o aço e o
    espaçamento dele; os próximos ferros criados no editor saem com elas (`ao_concluir(propriedades)`)."""
    nome = "Ler ferro"
    pedidos = ("Clique no ferro a ler",)
    raio_face = 0.05

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir
        self.lido: dict | None = None

    def clicar(self, doc, selecionados, ponto):
        o = ferro_perto(doc, _ponto(ponto), self.raio_face)
        if o is None:
            raise cd.ComandoRecusado("clique sobre um ferro")
        return self._ler(o)

    def _ler(self, o):
        self.lido = propriedades_do_ferro(o.ferro)
        self.terminou = True
        if self.ao_concluir is not None:
            self.ao_concluir(self.lido)
        return None

    def com_selecao(self, doc, selecionados):
        """O ferro já selecionado antes do botão é o lido (a ordem não importa, 24/11/2026 22h39)."""
        ferros = [o for o in doc.objetos if o.id in set(selecionados) and o.ferro is not None]
        return self._ler(ferros[0]) if len(ferros) == 1 else None


def barra_da_secao_perto(doc, ponto, raio: float, fora=()) -> str | None:
    """O id do símbolo de barra da seção do pilar (`aplicacao["barras_secao"]`) mais perto do ponto, até `raio` (m do
    documento); None se não há."""
    mapa = (doc.aplicacao or {}).get("barras_secao") if isinstance(doc.aplicacao, dict) else None
    if not mapa:
        return None
    melhor = None
    for o in doc.objetos:
        if o.id not in mapa or o.id in fora:
            continue
        g = dd.geometria(o)
        if g is None or not g.pontos:
            continue
        dist = math.dist(g.pontos[0], ponto)
        if dist <= raio and (melhor is None or dist < melhor[0]):
            melhor = (dist, o.id)
    return melhor[1] if melhor else None


class _GrampoManual(Ferramenta):
    """«Adicionar grampo» manual no pilar (pedido do Eng. Rodrigo, 22/11/2026): escolhe as duas barras da seção que o
    grampo liga (clique, ou Shift + clique) e Enter confirma; só de dois em dois. `ao_concluir(ids)` valida as faces
    e grava no pilar (devolve o motivo, texto, quando recusa)."""
    nome = "Grampo manual"
    pedidos = ("Primeira barra do grampo", "Segunda barra (na face oposta)", "Enter para adicionar o grampo")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir
        self.ids: list[str] = []

    @property
    def pedido(self) -> str:
        return self.pedidos[min(len(self.ids), 2)]

    def clicar(self, doc, selecionados, ponto):
        raio = 0.3 * doc.escala / 100.0                  # 3 mm de papel
        i = barra_da_secao_perto(doc, _ponto(ponto), raio)
        if i is None:
            raise cd.ComandoRecusado("clique numa barra da seção do pilar")
        if i in self.ids:
            raise cd.ComandoRecusado("essa barra já foi escolhida")
        if len(self.ids) >= 2:
            raise cd.ComandoRecusado("o grampo liga só dois ferros; Enter confirma os dois escolhidos")
        self.ids.append(i)
        return None

    def desfazer_ponto(self) -> None:
        if self.ids:
            self.ids.pop()

    def previa(self, cursor):
        return []

    def concluir(self, doc):
        self.terminou = True
        if len(self.ids) == 2 and self.ao_concluir is not None:
            r = self.ao_concluir(list(self.ids))
            if isinstance(r, str):                       # recusado (mesma face, não alinhadas): escolhe a 2ª de novo
                self.ids.pop()
                self.terminou = False
                raise cd.ComandoRecusado(r)
        return None


class _EstriboPelasBarras(Ferramenta):
    """«Inserir estribo fechado» e «Inserir grampo» no ritual do TQS V26 (levantamento de 28/11/2026, editor de
    pilares): «Selecione os ferros longitudinais na seção»; clique em cada barra, W (janela, dois cantos), C (cruzando,
    dois cantos), R passa a remover, A volta a acrescentar, P retoma a escolha anterior; Enter conclui e
    `ao_concluir(ids, tipo)` grava no pilar (devolve o motivo, texto, quando recusa; a escolha continua)."""
    nome = "Estribo pelas barras"
    _anterior: list = []                  # a escolha da última vez (P), entre usos da ferramenta

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, tipo: str = "fechado", **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir, self.tipo = ao_concluir, tipo
        self.ids: list[str] = []
        self.remover = False
        self.janela: str | None = None    # "W" ou "C" esperando os cantos
        self.canto = None

    @property
    def pedido(self) -> str:
        if self.janela is not None:
            return "Primeiro canto" if self.canto is None else "Segundo canto"
        acao = "Remova" if self.remover else "Selecione"
        return (f"{acao} os ferros longitudinais na seção ({len(self.ids)} escolhidos; W janela, C cruzando, "
                f"R remove, A acrescenta, P anterior, Enter conclui)")

    def opcao(self, letra: str) -> bool:
        letra = letra.upper()
        if letra in ("W", "C"):
            self.janela, self.canto = letra, None
        elif letra == "R":
            self.remover = True
        elif letra == "A":
            self.remover = False
        elif letra == "P":
            self.ids = list(_EstriboPelasBarras._anterior)
        else:
            return False
        return True

    def _aplicar(self, ids) -> None:
        for i in ids:
            if self.remover and i in self.ids:
                self.ids.remove(i)
            elif not self.remover and i not in self.ids:
                self.ids.append(i)

    def clicar(self, doc, selecionados, ponto):
        ponto = _ponto(ponto)
        if self.janela is not None:
            if self.canto is None:
                self.canto = ponto
                return None
            (x0, y0), (x1, y1) = self.canto, ponto
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            mapa = (doc.aplicacao or {}).get("barras_secao") or {}
            dentro = []
            for o in doc.objetos:
                g = dd.geometria(o) if o.id in mapa else None
                if g is not None and g.pontos and x0 <= g.pontos[0][0] <= x1 and y0 <= g.pontos[0][1] <= y1:
                    dentro.append(o.id)
            self.janela, self.canto = None, None
            self._aplicar(dentro)
            return None
        i = barra_da_secao_perto(doc, ponto, 0.3 * doc.escala / 100.0)          # 3 mm de papel
        if i is None:
            raise cd.ComandoRecusado("clique numa barra da seção do pilar")
        self._aplicar([i])
        return None

    def desfazer_ponto(self) -> None:
        if self.canto is not None:
            self.canto = None
        elif self.ids:
            self.ids.pop()

    def previa(self, cursor):
        if self.canto is None:
            return []
        (x0, y0), (x1, y1) = self.canto, _ponto(cursor)
        return [Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)]

    def destacados(self, doc):
        """As barras escolhidas acesas (TQS: a barra escolhida acende), um círculo em volta de cada uma."""
        r = 0.15 * doc.escala / 100.0
        out = []
        for o in doc.objetos:
            if o.id in self.ids:
                g = dd.geometria(o)
                if g is not None and g.pontos:
                    out.append(Primitiva("Círculo", [g.pontos[0]], raio=r))
        return out

    def concluir(self, doc):
        self.terminou = True
        if self.ids and self.ao_concluir is not None:
            r = self.ao_concluir(list(self.ids), self.tipo)
            if isinstance(r, str):
                self.terminou = False
                raise cd.ComandoRecusado(r)
            _EstriboPelasBarras._anterior = list(self.ids)
        return None


def _registrar(ferramenta, doc, dif, tipo: str, pontos, centro, **extra) -> None:
    """Avisa quem abriu a ferramenta (o editor) da operação de seção feita, nos eixos da seção, para gravá-la no pilar
    (`Pilar.secao_editor`, 22/11/2026), com os ids dos objetos criados (desfeitos no editor, ela não vale)."""
    cb = getattr(ferramenta, "ao_registrar", None)
    if cb is None or dif is None:
        return
    from estructo.pilares import editor_secao as es
    reg = es.operacao(doc, tipo, pontos, centro, **extra)
    if reg is not None:
        cb(reg[0], reg[1], [e.id for e in dif.criados])


def _corte_no_documento(doc, pontos, centro_lance):
    """Os objetos de ferro(s) em corte na seção do pilar e o croqui vencendo o lance (`pilares.editor_secao`)."""
    from estructo.aplicacoes import pilar_detalhe as pdt
    from estructo.pilares import editor_secao as es
    lance = es.lance_no_ponto(doc, centro_lance)
    if lance is None:
        raise cd.ComandoRecusado("clique na seção de um lance do pilar")
    m = doc.escala / 100.0
    try:
        novos, alterados = es.ferros_em_corte(doc, pontos, lance, nivel_simbolo=pdt.N_BARRA_CORTE,
                                              nivel_texto=pdt.N_TEXTOS, raio_simbolo=pdt.R_BARRA * m,
                                              passo=pdt.PASSO_BARRAS * m, chamada=pdt.CHAMADA_BARRA * m,
                                              altura_texto=pdt.T * 10.0)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from None
    criado = cd.criar(doc, novos)
    alt = tuple(cd.EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=novo) for o, novo in alterados)
    return cd.DiferencaDocumento(f"Ferro em corte ({len(pontos)})", doc.id, criados=criado.criados, alterados=alt)


class _FerroEmCorte(Ferramenta):
    """«Ferro em corte» no pilar (pedido do Eng. Rodrigo, 22/11/2026): um clique na seção põe a barra e, sozinho, o
    croqui dela vencendo o lance na elevação (cópia do longitudinal do lance, com a chamada)."""
    nome = "Ferro em corte"
    pedidos = ("Posição da barra na seção",)

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_registrar=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_registrar = ao_registrar

    def _depois_do_clique(self, doc, selecionados):
        p = self.pontos[-1]
        try:
            dif = _corte_no_documento(doc, [p], p)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise
        self.terminou = True
        _registrar(self, doc, dif, "barras", [p], p)
        return dif


class _BarrasPolares(Ferramenta):
    """«Barras em círculo» (pedido do Eng. Rodrigo, 22/11/2026): centro e a primeira barra; `ao_concluir()` dá a
    quantidade (n barras iguais no círculo, regular na seção circular) e o croqui vence o lance."""
    nome = "Barras em círculo"
    pedidos = ("Centro da distribuição", "Posição da primeira barra")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, quantidade: int | None = None,
                 ao_registrar=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir
        self.quantidade = quantidade
        self.ao_registrar = ao_registrar

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Círculo", [self.pontos[0]], raio=math.dist(self.pontos[0], _ponto(cursor)))]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        from estructo.pilares import editor_secao as es
        c, p = self.pontos
        n = self.ao_concluir() if self.ao_concluir is not None else self.quantidade
        if not n:
            self.terminou = True
            return None
        try:
            pts = es.pontos_polares(c, p, int(n))
            dif = _corte_no_documento(doc, pts, c)
            _registrar(self, doc, dif, "barras", pts, c)
        except (ValueError, cd.ComandoRecusado) as erro:
            self.pontos.pop()
            raise cd.ComandoRecusado(str(erro)) from None
        self.terminou = True
        return dif


class _EstriboCircular(_FerroBase):
    """«Estribo circular» (pedido do Eng. Rodrigo, 22/11/2026): centro e um ponto da face externa; as pontas como no
    P22 do escritório e o comprimento da armação."""
    nome = "Estribo circular"
    tipo = "estribo"
    uso_padrao = "estribo"
    pedidos = ("Centro do estribo", "Ponto da face externa")

    def __init__(self, *args, ao_registrar=None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.ao_registrar = ao_registrar

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Círculo", [self.pontos[0]], raio=math.dist(self.pontos[0], _ponto(cursor)))]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        from estructo.pilares import editor_secao as es
        c, p = self.pontos
        try:
            f = es.estribo_circular(doc, c, p, self.bitola, self.aco)
        except ValueError as erro:
            self.pontos.pop()
            raise cd.ComandoRecusado(str(erro)) from None
        f.quantidade = self.quantidade
        f.marca = self.marca if self.marca is not None else marca_automatica(doc, f)
        f.cotas_trechos = fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS      # a descrição na hora (27/11/2026)
        self.terminou = True
        dif = self._criar(doc, dd.ObjetoDesenho(self.nivel, ferro=f))
        _registrar(self, doc, dif, "estribo_circular", [], c, raio_doc=math.dist(c, p), bitola=float(self.bitola),
                   aco=self.aco, nivel=self.nivel)
        return dif


FERRAMENTAS_FERRO = {c.nome: c for c in (_FerroEmCorte, _BarrasPolares, _EstriboCircular, _GrampoManual, _EstriboPelasBarras, _LerFerro, _FerroReto, _Estribo, _Grampo, _FerroGenerico, _Faixa, _AdicionarAFaixa, _DuplicarFerro, _MoverPonta, _MoverPontaComTraspasse, _MoverFerro, _TabelaFerros,
                                         _ResumoAco, _JuntarFerros, _AgruparFerros, _DividirFerro, _QuebrarFerro, _AlterarDobra, _UnirFerros,
                                         _TagFerro)}
FERRAMENTAS.update(FERRAMENTAS_FERRO)


# --- dica e destaque cruzado do ferro (edição rápida de pilares do TQS V26, levantamento de 28/11/2026) ------------
# «Passar o mouse numa barra: dica "P1 1 ø 10" / "Estribo P3 30 ø 5"» e «clicar no texto do estribo: o estribo ACENDE
# na seção e no detalhe». Aqui a posição é a do escritório («N1»), não o «P1» do TQS.

def dica_do_ferro(f) -> str:
    """O texto da dica do ferro sob o cursor: «N1 1 ø 10», ou «Estribo N3 30 ø 5» para estribos e grampos."""
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho.ferros import texto_bitola
    base = f"N{f.marca} {fdz.quantidade_total(f)} ø {texto_bitola(float(f.bitola))}"
    return f"Estribo {base}" if f.tipo in ("estribo", "grampo") else base


def mesma_marca(doc, ids) -> list[str]:
    """Os objetos do documento do mesmo ferro dos escolhidos, fora os próprios: os outros ferros da marca e o que o
    detalhe desenhou no conjunto dela (as barras da seção, as linhas dos estribos na elevação; `ObjetoDesenho.conjunto`).
    O ferro escolhido dá «N<marca>» e as chaves do conjunto dele; o texto escolhido, os «N<k>» escritos nele."""
    from estructo.desenho import comandos_documento as cd
    escolhidos = set(ids)
    chaves: set[str] = set()
    for o in doc.objetos:
        if o.id not in escolhidos:
            continue
        if o.ferro is not None:
            chaves.add(f"N{int(o.ferro.marca)}")
        elif o.anotacao is not None and o.anotacao.tipo == "Texto":
            chaves |= {f"N{m}" for m in cd._MARCA_NO_TEXTO.findall(o.anotacao.texto or "")}
    if not chaves:
        return []

    def da_marca(o) -> bool:
        if o.ferro is not None and f"N{int(o.ferro.marca)}" in chaves:
            return True
        return o.anotacao is None and bool(cd.chaves_do_conjunto(o) & chaves)
    return [o.id for o in doc.objetos if o.id not in escolhidos and da_marca(o)]
