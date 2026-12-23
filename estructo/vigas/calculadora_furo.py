"""P.12e2: calculadora de furo em viga (pedido do Eng. Rodrigo, 30/11/2026 e 13/12/2026). Sem Qt.

Verificação isolada de UM furo que atravessa a largura da viga, a partir da seção e dos esforços de cálculo no trecho
do furo, sem o modelo. Não há conta nova: monta o trecho de viga e chama o MESMO motor das vigas do edifício
(`furos.verificar`, 13.2.5.1 da NBR 6118:2023 com a Emenda 1:2026; `furos.armar`, modelo de dois banzos da V.6c4b1) e o
mesmo reforço do detalhamento (`armacao._furos_armados`, V.6c4b2, D-416), com os critérios `vigas_furo_*`.

O trecho montado: a face do apoio em s = 0, o furo à distância pedida dela e, se houver, outro furo igual à distância
pedida; a envoltória é constante, com os esforços informados. Unidades: m, kN, kN·m, MPa; bitolas em mm.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from estructo.vigas import armacao as am
from estructo.vigas import furos as fur
from estructo.vigas import parametros as pm
from estructo.vigas.dimensionamento import ParametrosViga
from estructo.vigas.entrada import ApoioViga, FuroNaViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import Envoltoria

LARGURA_APOIO = 0.30               # m, só para o desenho e a face do apoio (não entra na conta)
CHAVES = ("vigas_furo_estribo_banzo_min", "vigas_furo_estribos_banzo_modo", "vigas_furo_dispensa_asw_banzo",
          "vigas_furo_suspensao_quatro_ramos_bw", "vigas_furo_ancoragem_50phi")


def criterios_padrao() -> dict:
    from estructo.criterios import POR_CHAVE
    return {k: POR_CHAVE[k].padrao for k in CHAVES}


def criterios_do_projeto(projeto, edificio) -> dict:
    """Os critérios de furo do edifício aberto (sem elemento: a calculadora não é uma viga do modelo)."""
    from estructo.criterios import valor_efetivo
    return {k: valor_efetivo(k, projeto.criterios, edificio.norma, edificio=edificio.id).valor for k in CHAVES}


@dataclass(frozen=True)
class DadosFuro:
    nome: str = "F1"
    bw: float = 0.20                   # m
    h: float = 0.50                    # m
    fck: float = 25.0                  # MPa
    cobrimento: float = 0.03           # m
    phi_long: float = 12.5             # mm, armadura longitudinal da viga
    phi_estribo: float = 5.0           # mm, estribo da viga (e da suspensão)
    circular: bool = False
    largura: float = 0.30              # m, ao longo da viga (diâmetro no circular)
    altura: float = 0.15               # m (igual à largura no circular)
    topo: float = 0.175                # m, do topo da viga ao topo do furo
    dist_apoio: float = 1.35           # m, da borda do furo à face do apoio mais próximo
    dist_furo: float | None = None     # m, entre faces até o furo vizinho; None = sem vizinho
    md_max: float = 55.0               # kN·m, maior Md positivo no trecho (traciona embaixo); 0 = não há
    md_min: float = 0.0                # kN·m, maior Md negativo no trecho (≤ 0); 0 = não há
    vd: float = 23.0                   # kN, maior |Vd| no trecho

    @property
    def altura_efetiva(self) -> float:
        return self.largura if self.circular else self.altura

    @property
    def abaixo(self) -> float:
        """m, do fundo do furo à face de baixo da viga."""
        return self.h - self.topo - self.altura_efetiva


@dataclass
class ResultadoFuro:
    """Tem os nomes que o motor e o detalhe leem de um `ResultadoViga` (entrada, parametros, envoltoria, furos)."""
    dados: DadosFuro
    entrada: VigaEntrada
    parametros: ParametrosViga
    envoltoria: Envoltoria
    furos: tuple[fur.VerifFuro, ...] = ()
    reforco: am.FuroArmado | None = None     # None: não atende (não há o que detalhar)
    avisos: list[str] = field(default_factory=list)
    oposto: "ResultadoFuro | None" = None    # momento que muda de sinal no trecho: a verificação com o outro sinal

    @property
    def verificacao(self) -> fur.VerifFuro:
        return self.furos[0]

    @property
    def armadura(self) -> fur.ArmaduraFuro | None:
        return self.verificacao.armadura

    @property
    def dispensa(self) -> bool:
        return self.verificacao.dispensa

    @property
    def ok(self) -> bool:
        return (self.dispensa or (self.armadura is not None and self.armadura.ok)) and (
            self.oposto is None or self.oposto.ok)

    @property
    def situacao(self) -> str:
        v = self.verificacao
        if v.dispensa:
            return "Dispensa a verificação da seção com o furo (13.2.5.1); reforço construtivo"
        if not v.ok_borda:
            return "Não atende: o furo está perto demais da face da viga"
        return "A seção com o furo atende, com o reforço" if self.ok else "Não atende: a seção com o furo não resiste"


def validar(d: DadosFuro) -> None:
    for valor, nome in ((d.bw, "a largura da viga"), (d.h, "a altura da viga"), (d.fck, "o fck"),
                        (d.largura, "a largura do furo"), (d.altura_efetiva, "a altura do furo")):
        if not valor > 0:
            raise ValueError(f"Informe {nome}, maior que zero.")
    if d.topo < 0 or d.abaixo < -1e-9:
        raise ValueError("O furo sai da altura da viga: reveja a altura do furo e a distância ao topo.")
    if d.dist_apoio < 0 or (d.dist_furo is not None and d.dist_furo < 0):
        raise ValueError("As distâncias ao apoio e ao furo vizinho não podem ser negativas.")
    if d.md_max < 0 or d.md_min > 0:
        raise ValueError("Informe o momento positivo ≥ 0 e o negativo ≤ 0.")


def calcular(d: DadosFuro, criterios: dict | None = None) -> ResultadoFuro:
    """Verifica o furo e, se a seção atende, monta as peças do reforço."""
    return _calcular(d, criterios)


def _calcular(d: DadosFuro, criterios: dict | None, sinal_oposto: bool = False) -> ResultadoFuro:
    """`sinal_oposto`: a segunda verificação do trecho em que o momento alterna. Sozinho, esse sinal deixaria o furo
    na «zona tracionada» e um furo pequeno seria dispensado; como a zona é alterna, ele vai sempre aos dois banzos."""
    validar(d)
    cr = {**criterios_padrao(), **(criterios or {})}
    a, hf = d.largura, d.altura_efetiva
    s = d.dist_apoio + a / 2.0
    furo = FuroNaViga(d.nome or "F1", s, a, hf, d.topo, d.circular)
    furos = (furo,)
    fim = s + a / 2.0 + max(d.h * 10.0, 5.0)              # m: a outra ponta fica longe, só o apoio informado conta
    if d.dist_furo is not None:
        furos += (FuroNaViga("vizinho", s + a + d.dist_furo, a, hf, d.topo, d.circular),)
        fim += a + d.dist_furo
    apoio = ApoioViga("Apoio", "pilar", -LARGURA_APOIO, 0.0)
    ent = VigaEntrada("calculadora", "Viga", d.bw, d.h, fim, (apoio,), (VaoViga(1, 0.0, fim, apoio, None),), furos)
    par = ParametrosViga(fck=d.fck, cobrimento=d.cobrimento, phi_estribo=d.phi_estribo, phi_long=d.phi_long,
                         furo_estribo_banzo_min=float(cr["vigas_furo_estribo_banzo_min"]))
    v = abs(d.vd)
    env = Envoltoria((0.0, fim), (d.md_max,) * 2, (d.md_min,) * 2, (v,) * 2, (-v,) * 2, (0.0,) * 2)
    r = ResultadoFuro(d, ent, par, env)
    verif = fur.verificar(r)[:1]
    if sinal_oposto:
        verif = (replace(verif[0], zona=fur.ALTERNA),)
    r.furos = fur.armar(r, verif)
    vf = r.verificacao
    aviso = vf.aviso()
    if aviso:
        r.avisos.append(aviso)
    if r.armadura is not None:
        r.avisos += r.armadura.avisos
    if not sinal_oposto and vf.zona == fur.ALTERNA and r.armadura is not None:
        # o motor dimensiona para o maior |Md|; com o outro sinal o banzo tracionado é o outro (e o comprimido também)
        r.oposto = _calcular(replace(d, **({"md_max": 0.0} if r.armadura.tracionado_embaixo else {"md_min": 0.0})),
                             criterios, sinal_oposto=True)
        r.avisos.append("O momento muda de sinal no trecho do furo: a seção foi verificada com os dois sinais"
                        + (" e o reforço cobre os dois." if r.ok else "."))
        if not r.oposto.ok:
            r.avisos.append("Com o momento do outro sinal a seção com o furo não resiste: "
                            + " ".join(r.oposto.armadura.avisos if r.oposto.armadura else ()))
    if r.ok:
        arm = am.ParametrosArmacao(
            estribo_banzo_furo_min=float(cr["vigas_furo_estribo_banzo_min"]) * 100.0,
            estribos_banzo_pela_largura=str(cr["vigas_furo_estribos_banzo_modo"]).startswith("Pela"),
            dispensa_asw_banzo_furo=float(cr["vigas_furo_dispensa_asw_banzo"]),
            suspensao_quatro_ramos_bw=float(cr["vigas_furo_suspensao_quatro_ramos_bw"]) * 100.0,
            ancoragem_furo_50phi=bool(cr["vigas_furo_ancoragem_50phi"]))
        [r.reforco] = am._furos_armados(r, arm, [], r.avisos)
        if r.oposto is not None:
            r.reforco = _envoltoria(r.reforco, r.oposto.reforco)
    return r


def _envoltoria(a: am.FuroArmado, b: am.FuroArmado) -> am.FuroArmado:
    """As peças que cobrem os dois sinais do momento: em cada lugar a de maior área, com a maior ancoragem."""
    pecas = []
    for papel, tipo in dict.fromkeys((p.papel, p.tipo) for p in (*a.pecas, *b.pecas)):
        par = [p for p in (a.peca(papel, tipo), b.peca(papel, tipo)) if p is not None]
        maior = max(par, key=lambda p: p.qtd * pm.area_barra(p.phi))
        pecas.append(replace(maior, reto=max(p.reto for p in par), ancoragem=max(p.ancoragem for p in par)))
    return replace(a, pecas=tuple(pecas))


def armacao(r: ResultadoFuro) -> am.ArmacaoViga:
    """A armação só com o reforço do furo, numerada a partir de N1, para o detalhe."""
    if r.reforco is None:
        raise ValueError("A seção com o furo não atende: não há reforço para detalhar.")
    arm = am.ArmacaoViga("Viga", [], [], [], [], [], am.ACO_TABELA[r.parametros.fyk], "60A", furos=[r.reforco])
    arm.numerar()
    return arm


def descricao_peca(p: am.PecaFuro) -> tuple[str, str]:
    """(onde fica, «n ø φ») de uma peça do reforço, para a tabela da tela."""
    onde = {("sup", "barra"): "Barras acima do furo", ("inf", "barra"): "Barras abaixo do furo",
            ("sup", "estribo"): "Estribos do banzo de cima", ("inf", "estribo"): "Estribos do banzo de baixo",
            ("suspensao", "estribo"): "Estribos de suspensão (metade de cada lado)"}[(p.papel, p.tipo)]
    return onde, f"{p.qtd} ø{p.phi:g}".replace(".", ",")
