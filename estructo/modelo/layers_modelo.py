"""Layers do modelador (IU.LM1, pedido do Eng. Rodrigo de 25/12/2026: «Crie layers específicos para cada tipo de elemento. Crie uma
caixa que possibilite ocultar os elementos por layer, como no autocad»). Sem Qt.

O layer não é guardado no elemento: sai do tipo dele e, na barra de aço, da função («Dependendo da função de modelo definido para a peça,
entra na layer específica»). Trocar a função ou pôr um perfil de aço no pilar muda o layer na hora, e as macros já criam cada peça no seu.

Só a tela de lançamento e as vistas 3D seguem o estado dos layers. As pranchas, o Ctrl+P e o DXF saem sempre completos, com os layers do
escritório (`estructo.desenho.layers_escritorio`), que são outra coisa.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from estructo.modelo import barras_metalicas as bm

CONCRETO, FUNDACOES, ACO, CARGAS, ANOTACAO = "Concreto", "Fundações", "Aço", "Cargas", "Anotação"
GRUPOS = (CONCRETO, FUNDACOES, ACO, CARGAS, ANOTACAO)


@dataclass(frozen=True)
class Layer:
    chave: str
    nome: str
    grupo: str
    cor: str            # a amostra da caixa; o aço sai nela no 3D e nas vistas de trabalho, e o resto segue as cores do esquema


LAYERS = (
    Layer("pilares", "Pilares", CONCRETO, "#C62828"),
    Layer("vigas", "Vigas", CONCRETO, "#2E7D32"),
    Layer("lajes", "Lajes", CONCRETO, "#8D99A6"),
    Layer("bordos", "Fechamentos de bordo", CONCRETO, "#6D7885"),
    Layer("enchimentos", "Cubetas e enchimentos", CONCRETO, "#B08968"),
    Layer("aberturas", "Aberturas e shafts", CONCRETO, "#0288D1"),
    Layer("vaos", "Vãos sem laje (X)", CONCRETO, "#5C9DD8"),
    Layer("furos_viga", "Furos em vigas", CONCRETO, "#00838F"),
    Layer("escadas", "Escadas", CONCRETO, "#7B1FA2"),
    Layer("rampas", "Rampas", CONCRETO, "#9C5BB5"),
    Layer("consolos", "Consolos", CONCRETO, "#AD5E1C"),
    Layer("paredes", "Paredes, piscinas e reservatórios", CONCRETO, "#4E6E8E"),
    Layer("muros", "Muros de arrimo", CONCRETO, "#795548"),
    Layer("cortinas", "Cortinas de estacas", CONCRETO, "#5D4037"),
    Layer("sapatas", "Sapatas", FUNDACOES, "#EF6C00"),
    Layer("blocos", "Blocos e estacas", FUNDACOES, "#F9A825"),
    Layer("tubuloes", "Tubulões", FUNDACOES, "#BF8F00"),
    Layer("vigas_alavanca", "Vigas alavanca", FUNDACOES, "#A1662F"),
    Layer("radier", "Radier e lajes sobre o solo", FUNDACOES, "#8C7B52"),
    Layer("pilares_metalicos", "Pilares metálicos", ACO, "#AD1457"),
    Layer("trelicado_banzos", "Pilares treliçados: banzos", ACO, "#D81B60"),
    Layer("trelicado_travejamento", "Pilares treliçados: travejamento", ACO, "#F06292"),
    Layer("vigas_metalicas", "Vigas metálicas", ACO, "#00695C"),
    Layer("vigas_cobertura", "Vigas de cobertura", ACO, "#00897B"),
    Layer("banzos", "Banzos superiores", ACO, "#1565C0"),
    Layer("banzos_inferiores", "Banzos inferiores", ACO, "#42A5F5"),
    Layer("montantes", "Montantes", ACO, "#5E35B1"),
    Layer("diagonais", "Diagonais", ACO, "#9575CD"),
    Layer("tercas", "Terças", ACO, "#558B2F"),
    Layer("correntes", "Correntes", ACO, "#9CCC65"),
    Layer("contraventamentos", "Contraventamentos", ACO, "#E65100"),
    Layer("tirantes", "Tirantes", ACO, "#FFA726"),
    Layer("longarinas", "Longarinas de fechamento", ACO, "#6D4C41"),
    Layer("montantes_fechamento", "Montantes de fechamento", ACO, "#A1887F"),
    Layer("ombreiras", "Ombreiras", ACO, "#BCAAA4"),
    Layer("barrotes", "Barrotes da cobertura", ACO, "#90A4AE"),
    Layer("maos_francesas", "Mãos-francesas", ACO, "#C0CA33"),
    Layer("longarinas_escada", "Longarinas de escada", ACO, "#5E35B1"),
    Layer("travessas_escada", "Travessas de escada", ACO, "#9575CD"),
    Layer("guarda_corpos", "Guarda-corpos", ACO, "#F9A825"),
    Layer("escadas_marinheiro", "Escadas marinheiro", ACO, "#00838F"),
    Layer("escadas_helicoidais", "Escadas helicoidais", ACO, "#5E35B1"),
    Layer("nervuras_de_piso", "Nervuras de piso", ACO, "#8D6E63"),
    Layer("requadros_de_piso", "Requadros de piso", ACO, "#5D7A8C"),
    Layer("barras", "Outras barras", ACO, "#607D8B"),
    Layer("chapas", "Chapas", ACO, "#EF6C00"),
    Layer("parafusos", "Parafusos", ACO, "#8D6E63"),
    Layer("soldas", "Símbolos de solda", ACO, "#D500A0"),
    Layer("nos", "Nós", ACO, "#37474F"),
    Layer("cargas", "Cargas", CARGAS, "#2E9E5B"),
    Layer("eixos", "Eixos de locação", ANOTACAO, "#AA5500"),
    Layer("cotas", "Cotas", ANOTACAO, "#00A0A0"),
    Layer("textos", "Textos, notas e títulos", ANOTACAO, "#3E4A59"),
    Layer("simbolos", "Níveis, tags e símbolos", ANOTACAO, "#7A8699"),
    Layer("hachuras", "Hachuras", ANOTACAO, "#A9B0BA"),
    Layer("detalhes", "Detalhes típicos", ANOTACAO, "#8E44AD"),
    Layer("referencias", "Arquitetura e referências", ANOTACAO, "#9AA3AF"),
    Layer("cortes", "Cortes", ANOTACAO, "#D98E04"),
    Layer("sondagens", "Sondagens", ANOTACAO, "#6B8E23"),
    Layer("volumetria", "Volumetria", ANOTACAO, "#80A0C0"),
)
POR_CHAVE = {x.chave: x for x in LAYERS}
_RGB = {x.chave: tuple(int(x.cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5)) for x in LAYERS}
COM_AS_ISOLADAS = frozenset({"eixos"})
SEM_CONTAGEM = frozenset({"enchimentos", "vaos", "nos"})        # saem das lajes, das vigas e das barras: não são só os guardados

DA_FUNCAO = {"Barra": "barras", "Contraventamento": "contraventamentos", "Terça": "tercas", "Viga de cobertura": "vigas_cobertura",
             "Banzo": "banzos", "Banzo inferior": "banzos_inferiores", "Montante": "montantes", "Diagonal": "diagonais", "Tirante": "tirantes",
             bm.PILAR: "pilares_metalicos", bm.CORRENTE: "correntes", bm.LONGARINA: "longarinas", bm.MONTANTE: "montantes_fechamento",
             bm.MAO: "maos_francesas", bm.OMBREIRA: "ombreiras", bm.BARROTE: "barrotes", bm.LONGARINA_DE_ESCADA: "longarinas_escada", bm.TRAVESSA_DE_ESCADA: "travessas_escada",
             bm.GUARDA_CORPO: "guarda_corpos", bm.MARINHEIRO: "escadas_marinheiro",
             bm.HELICOIDAL: "escadas_helicoidais", bm.NERVURA: "nervuras_de_piso", bm.REQUADRO: "requadros_de_piso"}

# lista do pavimento → layer; pilares, vigas, lajes e desenhos dependem do elemento
_DO_PAVIMENTO = {"aberturas": "aberturas", "bordos": "bordos", "furos_viga": "furos_viga", "volumetria": "volumetria", "escadas": "escadas",
                 "blocos": "blocos", "sapatas": "sapatas", "tubuloes": "tubuloes", "vigas_alavanca": "vigas_alavanca", "muros": "muros",
                 "cortinas": "cortinas", "consolos": "consolos", "paredes": "paredes", "piscinas": "paredes", "sondagens": "sondagens",
                 "cargas_pontuais": "cargas", "cargas_cobertura": "cargas", "impactos_pilar": "cargas", "cargas_reservatorio": "cargas",
                 "cargas_empuxo": "cargas", "alinhamentos_alvenaria": "cargas", "cortes": "cortes"}
# tipo da figura da planta ou do sólido do 3D, para o que não está nas listas (cubeta, parede da piscina, estaca)
DO_TIPO = {"Pilar": "pilares", "Viga": "vigas", "Laje": "lajes", "Abertura": "aberturas", "Bordo": "bordos", "Escada": "escadas",
           "Cubeta": "enchimentos", "Muro": "muros", "Parede": "paredes", "Bloco": "blocos", "Cortina": "cortinas", "Sondagem": "sondagens",
           "Carga": "cargas", "Eixo": "eixos", "Sapata": "sapatas", "Tubulão": "tubuloes", "Consolo": "consolos", "Estaca": "blocos",
           "VigaAlavanca": "vigas_alavanca", "Barra metálica": "barras", "Barra": "barras", "Volumetria": "volumetria",
           "Chapa": "chapas", "Parafusos": "parafusos"}
_DO_DESENHO = {"Texto": "textos", "Nota": "textos", "Título": "textos", "Chamada": "textos", "Hachura": "hachuras"}


def do_desenho(d) -> str:
    if d.tipo.startswith("Cota"):
        return "cotas"
    if d.tipo == "Detalhe":
        return "referencias" if isinstance(d.conteudo, dict) and d.conteudo.get("tamanho_real") else "detalhes"
    return _DO_DESENHO.get(d.tipo, "simbolos")


def da_barra(barra, no_trelicado: str = "") -> str:
    """O layer da barra de aço pela função. `no_trelicado`: a peça que ela é na macro do pilar treliçado, «BZ» ou outra; vale enquanto a
    função é a que a macro deu."""
    if no_trelicado == "BZ" and barra.funcao == "Banzo":
        return "trelicado_banzos"
    if no_trelicado and no_trelicado != "BZ" and barra.funcao in ("Montante", "Diagonal"):
        return "trelicado_travejamento"
    return DA_FUNCAO.get(barra.funcao, "barras")


def do_aco(edificio) -> dict[str, str]:
    """{id: layer} dos elementos metálicos."""
    from estructo.modelo.conjuntos_metalicos import PILAR
    mapa = {p.id: "pilares_metalicos" for p in edificio.pilares if any(lc.perfil for lc in p.lances)}
    trelicado = {ident: "BZ" if chave.rpartition("|")[2].startswith("BZ") else "alma"
                 for c in edificio.conjuntos_metalicos if c.tipo == PILAR for chave, ident in c.barras.items()}
    for b in edificio.barras_metalicas:
        mapa[b.id] = da_barra(b, trelicado.get(b.id, ""))
    mapa.update((c.id, "chapas") for c in edificio.chapas_metalicas)
    mapa.update((g.id, "parafusos") for g in edificio.parafusos_metalicos)
    mapa.update((v.id, "vigas_metalicas") for pav in edificio.pavimentos for v in pav.vigas if v.perfil)
    return mapa


def cores_do_aco(edificio) -> dict[str, tuple[float, float, float]]:
    """{id: cor do layer, de 0 a 1} dos elementos metálicos, para o 3D («em cores de acordo com a layer», 25/12/2026)."""
    return {i: _RGB[layer] for i, layer in do_aco(edificio).items()}


def dos_elementos(edificio) -> dict[str, str]:
    """{id: layer} de tudo o que o edifício guarda e as vistas mostram."""
    from estructo.fundacoes.kv_nspt import no_solo
    from estructo.modelo.rampas_lancamento import em_rampa
    mapa = {p.id: "pilares" for p in edificio.pilares}
    mapa.update((n.id, "nos") for n in edificio.nos_metalicos)
    mapa.update((c.id, "cargas") for c in edificio.cargas_de_plano)              # MET.35
    mapa.update((s.id, "soldas") for s in edificio.soldas_metalicas)        # MET.41: fora de `do_aco`, que dá a cor das peças
    mapa.update((x.id, "eixos") for x in edificio.eixos)
    mapa.update((c.id, "cortes") for c in edificio.cortes)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            mapa[v.id] = "vigas"
        for laje in pav.lajes:
            mapa[laje.id] = "rampas" if em_rampa(laje) else "radier" if no_solo(laje) else "lajes"
        for lista, layer in _DO_PAVIMENTO.items():
            for x in getattr(pav, lista):
                mapa[x.id] = layer
        for d in pav.desenhos:
            mapa[d.id] = do_desenho(d)
    mapa.update(do_aco(edificio))
    return mapa


def do_id(ident: str, mapa: dict[str, str], tipo: str = "") -> str:
    """O layer do id que as vistas usam: o do elemento, o da peça do 3D («id@pavimento#n»), o da carga e o da cubeta de dentro da laje.
    Vazio: não é de nenhum layer."""
    achado = mapa.get(ident)
    if achado is not None:
        return achado
    if "#carga:" in ident:
        return "cargas"
    if "@" in ident:
        achado = mapa.get(ident.rsplit("@", 1)[0])
        if achado is not None:
            return achado
    if "#" in ident:
        from estructo.modelo.enchimentos import objeto_da_laje
        if objeto_da_laje(ident) is not None:
            return "enchimentos"
    return DO_TIPO.get(tipo, "")


def contagem(edificio, mapa: dict[str, str] | None = None) -> dict[str, int]:
    return dict(Counter((dos_elementos(edificio) if mapa is None else mapa).values()))


def existem(edificio, quantos: dict[str, int]) -> set[str]:
    """Os layers com alguma coisa no edifício."""
    lajes = [x for p in edificio.pavimentos for x in p.lajes]
    com_carga = any(getattr(x, "cargas", None) for p in edificio.pavimentos for x in (*p.lajes, *p.vigas))
    return ({c for c, n in quantos.items() if n} | ({"enchimentos"} if any(x.tipo in ("Nervurada", "Treliçada") for x in lajes) else set())
            | ({"vaos"} if any(p.vigas for p in edificio.pavimentos) else set()) | ({"cargas"} if com_carga else set())
            | ({"nos"} if edificio.barras_metalicas else set()))


@dataclass
class EstadoLayers:
    """O que a caixa de layers de um edifício tem ligado, como no AutoCAD.

    Oculto (lâmpada apagada): não se desenha nem se escolhe; «Reexibir todos» acende. Congelado: além disso sai do enquadrar da planta e
    só volta com «Descongelar». Bloqueado: aparece esmaecido na planta, dá captura, mas não se escolhe nem se altera.

    `pecas` e `so_pecas` (MET.26) ocultam e isolam elementos escolhidos, por cima dos layers; como no AutoCAD, duram a sessão."""
    ocultos: frozenset = frozenset()
    congelados: frozenset = frozenset()
    bloqueados: frozenset = frozenset()
    pecas: frozenset = frozenset()              # ids ocultos
    so_pecas: frozenset = frozenset()           # com algum, só estes elementos aparecem
    # MET.22g: chaves dos grupos ocultos e dos bloqueados; vêm do projeto (`LayersDoEdificio.esquecer`), não se guardam aqui
    dos_grupos: frozenset = field(default=frozenset(), compare=False)
    presos: frozenset = field(default=frozenset(), compare=False)
    anteriores: list = field(default_factory=list, compare=False)       # os estados de antes de cada ação, do mais antigo ao último
    MAXIMO = 30

    @property
    def fora(self) -> frozenset:
        return self.ocultos | self.congelados

    @property
    def esconde(self) -> bool:
        """Alguma coisa não aparece, por layer ou por peça."""
        return bool(self.fora or self.pecas or self.so_pecas or self.dos_grupos)

    @property
    def padrao(self) -> bool:
        return not (self.esconde or self.prende)

    @property
    def prende(self) -> bool:
        """Alguma coisa não se escolhe nem se altera, por layer ou por grupo."""
        return bool(self.bloqueados or self.presos)

    @property
    def chave(self) -> tuple:
        """Tudo o que decide o desenho da planta."""
        return self.fora, self.bloqueados, self.pecas, self.so_pecas, self.dos_grupos, self.presos

    def _valor(self) -> tuple:
        return self.ocultos, self.congelados, self.bloqueados, self.pecas, self.so_pecas

    def _mudar(self, ocultos=None, congelados=None, bloqueados=None, pecas=None, so_pecas=None) -> bool:
        antes = self._valor()
        novo = (*(a if n is None else frozenset(n) & POR_CHAVE.keys() for a, n in zip(antes, (ocultos, congelados, bloqueados))),
                *(a if n is None else frozenset(n) for a, n in zip(antes[3:], (pecas, so_pecas))))
        if novo == antes:
            return False
        self.anteriores = [*self.anteriores, antes][-self.MAXIMO:]
        self.ocultos, self.congelados, self.bloqueados, self.pecas, self.so_pecas = novo
        return True

    def ocultar(self, chaves) -> bool:
        return self._mudar(ocultos=self.ocultos | set(chaves))

    def reexibir(self, chaves=None) -> bool:
        """Acende os layers. Sem `chaves`, todos, com as peças ocultas ou isoladas. O congelado continua congelado."""
        return self._mudar(ocultos=(), pecas=(), so_pecas=()) if chaves is None else self._mudar(ocultos=self.ocultos - set(chaves))

    def ocultar_pecas(self, ids) -> bool:
        ids = frozenset(ids)
        resto = self.so_pecas - ids                    # ocultas todas as isoladas, o isolamento acaba
        return self._mudar(pecas=self.pecas | ids, so_pecas=resto)

    def isolar_pecas(self, ids) -> bool:
        """Só estes elementos à vista, com os eixos de locação."""
        ids = frozenset(ids)
        return bool(ids) and self._mudar(pecas=self.pecas - ids, so_pecas=ids)

    def reexibir_pecas(self) -> bool:
        return self._mudar(pecas=(), so_pecas=())

    def congelar(self, chaves) -> bool:
        return self._mudar(congelados=self.congelados | set(chaves))

    def descongelar(self, chaves=None) -> bool:
        return self._mudar(congelados=() if chaves is None else self.congelados - set(chaves))

    def bloquear(self, chaves) -> bool:
        return self._mudar(bloqueados=self.bloqueados | set(chaves))

    def desbloquear(self, chaves=None) -> bool:
        return self._mudar(bloqueados=() if chaves is None else self.bloqueados - set(chaves))

    def isolar(self, chaves) -> bool:
        """Só estes à vista: acende e descongela os escolhidos e apaga os outros."""
        chaves = frozenset(chaves) & POR_CHAVE.keys()
        return bool(chaves) and self._mudar(ocultos=POR_CHAVE.keys() - chaves, congelados=self.congelados - chaves)

    def anterior(self) -> bool:
        if not self.anteriores:
            return False
        self.ocultos, self.congelados, self.bloqueados, self.pecas, self.so_pecas = self.anteriores.pop()
        return True

    def para_dados(self) -> dict:
        return {"ocultos": sorted(self.ocultos), "congelados": sorted(self.congelados), "bloqueados": sorted(self.bloqueados)}

    @classmethod
    def de_dados(cls, dados) -> "EstadoLayers":
        dados = dados if isinstance(dados, dict) else {}

        def ler(nome: str) -> frozenset:
            valor = dados.get(nome)
            return frozenset(c for c in valor if isinstance(c, str) and c in POR_CHAVE) if isinstance(valor, (list, tuple)) else frozenset()
        return cls(ler("ocultos"), ler("congelados"), ler("bloqueados"))


class LayersDoEdificio:
    """O estado dos layers de um edifício com o layer de cada elemento dele. `esquecer` depois que o modelo muda: o mapa se refaz na
    próxima consulta, e só quando algum layer está oculto, congelado ou bloqueado."""

    def __init__(self, edificio, estado: EstadoLayers | None = None) -> None:
        self.edificio, self.estado = edificio, estado or EstadoLayers()
        self._mapa = None
        self.esquecer()

    def esquecer(self) -> None:
        self._mapa = None
        self._isoladas = (None, frozenset())
        grupos = [g for g in self.edificio.grupos_3d if g.chaves]          # o por regra é da vista 3D
        self.estado.dos_grupos = frozenset(c for g in grupos if not g.visivel for c in g.chaves)
        self.estado.presos = frozenset(c.rsplit("@", 1)[0] for g in grupos if g.bloqueado for c in g.chaves)

    @property
    def mapa(self) -> dict[str, str]:
        if self._mapa is None:
            self._mapa = dos_elementos(self.edificio)
        return self._mapa

    def layer(self, ident: str, tipo: str = "") -> str:
        return do_id(ident, self.mapa, tipo)

    @property
    def isoladas(self) -> frozenset:
        """As peças isoladas que ainda existem. Sem nenhuma, nada está isolado: o edifício não some com o conjunto apagado."""
        pedidas = self.estado.so_pecas
        if self._isoladas[0] is not pedidas:
            self._isoladas = pedidas, frozenset(pedidas & self.mapa.keys())
        return self._isoladas[1]

    def escolhivel(self, ident: str) -> bool:
        return self.visivel(ident) and not self.bloqueado(ident)

    def ligado(self, layer: str) -> bool:
        return layer not in self.estado.ocultos and layer not in self.estado.congelados

    def desenhado(self, layer: str) -> bool:
        """O que se desenha sem ser de um elemento só (vãos, cargas, nós): com peças isoladas, só os eixos ficam."""
        return self.ligado(layer) and (not self.isoladas or layer in COM_AS_ISOLADAS)

    def visivel(self, ident: str, tipo: str = "") -> bool:
        estado = self.estado
        if not estado.esconde:
            return True
        layer = self.layer(ident, tipo)
        isoladas = self.isoladas
        if estado.pecas or isoladas or estado.dos_grupos:
            dono = self._dono(ident)
            if ident in estado.dos_grupos or dono in estado.dos_grupos:
                return False
            if dono in estado.pecas or isoladas and dono not in isoladas and layer not in COM_AS_ISOLADAS:
                return False
        return self.ligado(layer)

    def invisiveis(self, elementos) -> set[str]:
        """Dos (id, tipo), os que não são `visivel`; o mapa e o estado lidos uma vez só (MT.2)."""
        estado = self.estado
        if not estado.esconde:
            return set()
        if estado.pecas or estado.so_pecas or estado.dos_grupos:
            return {i for i, tipo in elementos if not self.visivel(i, tipo)}
        mapa, fora = self.mapa, estado.fora
        return {i for i, tipo in elementos if do_id(i, mapa, tipo) in fora}

    def bloqueado(self, ident: str, tipo: str = "") -> bool:
        estado = self.estado
        return bool(estado.bloqueados) and self.layer(ident, tipo) in estado.bloqueados or bool(estado.presos) and self._dono(ident) in estado.presos

    def _dono(self, ident: str) -> str:
        return ident if ident in self.mapa else ident.rsplit("@", 1)[0]

    def onde_travou(self, ident: str) -> str:
        """«o layer «Vigas metálicas»» ou «o grupo «Pórtico 2»», do elemento bloqueado, e onde se destrava."""
        dono = self._dono(ident)
        grupo = next((g for g in self.edificio.grupos_3d if g.bloqueado and any(c.rsplit("@", 1)[0] == dono for c in g.chaves)), None)
        return f"o grupo «{grupo.nome}»" if grupo is not None else f"o layer «{POR_CHAVE[self.layer(ident)].nome}»"

    def recusa(self, diferenca) -> str:
        """Por que a diferença não pode ser feita: altera ou apaga o que está num layer ou grupo bloqueado. Vazio: pode."""
        if not self.estado.prende:
            return ""
        presos: dict[str, list[str]] = {}
        for e in (*diferenca.apagados, *diferenca.alterados):
            if self.bloqueado(e.id):
                nome = getattr(e.objeto if e.antes is None else e.antes, "nome", "") or ""
                presos.setdefault(self.onde_travou(e.id), []).append(nome)
        if not presos:
            return ""
        onde, nomes = next(iter(presos.items()))
        nomes = sorted({n for n in nomes if n})
        quais = f" ({', '.join(nomes[:3])}{'…' if len(nomes) > 3 else ''})" if nomes else ""
        return f"{onde}{quais} está bloqueado; desbloqueie na caixa de {'grupos' if onde.startswith('o grupo') else 'layers'}"
