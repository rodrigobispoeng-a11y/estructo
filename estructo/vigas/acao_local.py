"""FR.3a: balancim, gancho de fachada e impacto de veículo em viga e laje (procedimento França 9074, D-1064, D-1163).

A força localizada na borda da viga (ou da laje) dobra a alma da viga «no sentido da largura» (ou a laje junto da
borda) como uma laje em balanço. O cálculo é por metro de borda, com a estática à mão do procedimento reescrita com as
nossas palavras (nada do texto ou das tabelas do 9074 vem para cá; as tabelas só serviram de conferência, D-1061):

    balancim:  P por apoio, a um braço e da face, apoios a cada a       m_d = γ_b · P · e / a
    gancho:    F no topo da inversão, de altura L, espraiando a 45° até a laje, largura 2·L limitada a b_max
                                                                       m_d = γ_g · F · L / mín(2·L; b_max)
               (com L → 0, a laje: F/2 por metro, o limite da fórmula; com L ≤ b_max/2 a razão é sempre 1/2)
    impacto:   F a uma altura y do piso, espraiando a 45°: largura 2·y      m_d = γ_i · F · y / (2·y) = γ_i · F / 2

Os γ são os do procedimento: 1,2 no balancim e no impacto (a força já é um valor de projeto majorado só em parte) e
1,0 no gancho. Ação excepcional fora das combinações normais (NBR 8681, D-1064): verificação local, não entra no
pórtico nem na grelha. A NBR 6120:2019 não dá força de impacto de veículo em viga ou borda de laje (a Tabela 13B dá a
de pilares, `cargas.impacto`); vale o valor do procedimento (D-1163, hipótese).

Armadura: flexão simples de uma faixa de 100 cm com a espessura da peça (bw da viga; h da laje), pelo motor do VigaCalc
(`vigas.flexao`, 17.2.2), com a mínima da 17.3.5.2.1 (a da Tabela 19.1 para a armadura negativa da laje é a mesma ρmin).
Na viga, a área por metro é a de UM ramo do estribo e soma-se à da cortante calculada SEM a mínima (17.7.2.3, como a
torção); a soma nunca fica abaixo da da cortante com a mínima (`tc.estribos(..., local=)`). Viga com gancho e inversão
até 30 cm: só a armadura mínima (procedimento). Unidades: kN, m; áreas em cm²/m. Sem Qt.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.unidades import KN_POR_TF
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

from estructo.modelo.elementos import ACOES_LOCAIS_VIGA as ACOES_LOCAIS

NENHUMA, BALANCIM, GANCHO, IMPACTO = ACOES_LOCAIS
FAIXA = 1.0                      # m: faixa de cálculo (por metro de borda)


@dataclass(frozen=True)
class ParametrosAcaoLocal:
    """Forças e braços do procedimento (critérios `vigas_acao_local_*`; padrões = procedimento França 9074)."""
    balancim_forca: float = 1.5 * KN_POR_TF        # kN por apoio
    balancim_braco: float = 1.00                   # m da face da viga
    balancim_espacamento: float = 1.50             # m entre apoios
    gancho_forca: float = 1.5 * KN_POR_TF          # kN
    gancho_largura_max: float = 1.50               # m: largura máxima do espraiamento
    gancho_inversao_minima: float = 0.30           # m: até ela, a viga com gancho fica só com a mínima
    gancho_inversao_maxima: float = 0.75           # m: campo de validade do procedimento (além dele, aviso)
    impacto_forca: float = 2.5 * KN_POR_TF         # kN (a altura de aplicação se cancela: F·y/(2·y))
    gama_balancim: float = 1.2
    gama_gancho: float = 1.0
    gama_impacto: float = 1.2
    bw_minimo: float = 0.14                        # m: viga
    h_laje_minimo: float = 0.11                    # m: laje
    s_minimo_estribo: float = 0.10                 # m: abaixo dele, sobe a bitola do estribo
    laje_reto_minimo: float = 1.40                 # m: trecho reto do negativo de borda da laje (balancim e gancho)


PADRAO = ParametrosAcaoLocal()


@dataclass(frozen=True)
class ResultadoAcaoLocal:
    tipo: str
    md: float                 # kN·m/m, momento de cálculo por metro de borda
    espessura: float          # m: bw da viga ou h da laje
    d: float                  # m
    as_calc: float            # cm²/m
    as_min: float             # cm²/m
    so_minima: bool           # viga com gancho e inversão pequena
    avisos: tuple[str, ...] = ()
    # FR.4c2 (D-1167): com o critério `vigas_desnivel_laje_minima` desligado, o negativo da laje na viga de desnível
    # entra só com a área calculada (o padrão é com a mínima, como a ação local)
    sem_minima: bool = False

    @property
    def mk(self) -> float:
        """kN·m/m: Md/γf (o «m_k» do procedimento, para conferência)."""
        return self.md / pm.PADRAO.gama_f

    @property
    def area(self) -> float:
        """cm²/m a dispor: a calculada, respeitada a mínima (ou só a mínima)."""
        if self.sem_minima:
            return self.as_calc
        return self.as_min if self.so_minima else max(self.as_calc, self.as_min)

    @property
    def por_cm(self) -> float:
        """cm²/cm (unidade dos estribos do VigaCalc)."""
        return self.area / 100.0


def momento(tipo: str, inversao: float = 0.0, par: ParametrosAcaoLocal = PADRAO, viga: bool = True) -> float:
    """m_d em kN·m por metro de borda (estática do cabeçalho). `inversao` (m): altura da viga acima da laje (gancho);
    na laje (`viga=False`) o gancho fica sempre com F/2 por metro."""
    if tipo == BALANCIM:
        return par.gama_balancim * par.balancim_forca * par.balancim_braco / par.balancim_espacamento
    if tipo == GANCHO:
        L = max(0.0, float(inversao)) if viga else 0.0
        razao = 0.5 if 2.0 * L <= par.gancho_largura_max else L / par.gancho_largura_max
        return par.gama_gancho * par.gancho_forca * razao
    if tipo == IMPACTO:
        return par.gama_impacto * par.impacto_forca / 2.0     # F·y/(2·y), espraiamento a 45°
    if tipo == NENHUMA or not tipo:
        return 0.0
    raise ValueError(f"ação local desconhecida: {tipo}")


def calcular(tipo: str, espessura: float, cobrimento: float, phi: float, fck: float, fyk: float = 500.0,
             inversao: float = 0.0, viga: bool = True, par: ParametrosAcaoLocal = PADRAO,
             crit: pm.Criterios = pm.PADRAO) -> ResultadoAcaoLocal | None:
    """Armadura por metro de borda. espessura e cobrimento em m; φ em mm (o do estribo na viga, o da barra na laje)."""
    if tipo in (NENHUMA, "", None):
        return None
    md = momento(tipo, inversao, par, viga)
    d_linha = cobrimento + phi / 2000.0
    r = fx.dimensionar_md(FAIXA, espessura, d_linha, fck, md, fyk, crit=crit)
    avisos = []
    if viga and espessura < par.bw_minimo - 1e-9:
        avisos.append(f"{tipo}: viga com bw = {fx._n(espessura * 100, 0)} cm, menor que o mínimo de "
                      f"{fx._n(par.bw_minimo * 100, 0)} cm do procedimento (D-1163).")
    if not viga and espessura < par.h_laje_minimo - 1e-9:
        avisos.append(f"{tipo}: laje com h = {fx._n(espessura * 100, 0)} cm, menor que o mínimo de "
                      f"{fx._n(par.h_laje_minimo * 100, 0)} cm do procedimento (D-1163).")
    if tipo == GANCHO and viga and inversao > par.gancho_inversao_maxima + 1e-9:
        avisos.append(f"{tipo}: inversão de {fx._n(inversao * 100, 0)} cm, além dos "
                      f"{fx._n(par.gancho_inversao_maxima * 100, 0)} cm do campo do procedimento; conferir à parte.")
    if tipo == GANCHO and viga and inversao <= 1e-9:
        avisos.append(f"{tipo}: inversão da viga não informada; adotada só a armadura mínima (inversão ≤ "
                      f"{fx._n(par.gancho_inversao_minima * 100, 0)} cm). Informar a inversão (D-1163).")
    if not r.ok or r.armadura_dupla:
        avisos.append(f"{tipo}: a espessura de {fx._n(espessura * 100, 0)} cm não resiste a m_d = "
                      f"{fx._n(md)} kN·m/m em armadura simples; aumentar a peça.")
    so_minima = tipo == GANCHO and viga and inversao <= par.gancho_inversao_minima + 1e-9
    return ResultadoAcaoLocal(tipo, md, espessura, r.d / 100.0, r.as_calc, r.as_min, so_minima, tuple(avisos))


DESNIVEL = "Desnível de laje"        # FR.4c2: não é ação da viga (a lista do modelo é `ACOES_LOCAIS`)


def calcular_desnivel(md: float, bw: float, cobrimento: float, phi: float, fck: float, fyk: float = 500.0,
                      crit: pm.Criterios = pm.PADRAO, com_minima: bool = True) -> ResultadoAcaoLocal:
    """FR.4c2 (procedimento França 9504, D-1167): na viga de desnível entre duas lajes, o negativo da laje (m_d por
    metro, de cálculo, kN·m/m) passa de um topo ao outro pela alma, que trabalha como uma laje de espessura bw num
    plano vertical: flexão simples de uma faixa de 100 cm × bw (17.2.2), d = bw − c − φt/2. A área sai num ramo do
    estribo («As(bw)» do procedimento), somada à da cortante sem a mínima e à da torção, como a ação local (FR.3a).
    Com a mínima da 17.3.5.2.1 por padrão (HIPÓTESE CONSERVADORA, como a ação local); `com_minima=False` deixa só a
    calculada (critério `vigas_desnivel_laje_minima`, D-1167). bw, cobrimento em m; φ do estribo em mm."""
    d_linha = cobrimento + phi / 2000.0
    r = fx.dimensionar_md(FAIXA, bw, d_linha, fck, md, fyk, crit=crit)
    avisos = []
    if not r.ok or r.armadura_dupla:
        avisos.append(f"{DESNIVEL}: a alma de {fx._n(bw * 100, 0)} cm não resiste a m_d = {fx._n(md)} kN·m/m do "
                      "negativo da laje em armadura simples; aumentar bw (D-1167).")
    return ResultadoAcaoLocal(DESNIVEL, md, bw, r.d / 100.0, r.as_calc, r.as_min, False, tuple(avisos),
                              sem_minima=not com_minima)


def texto(r: ResultadoAcaoLocal) -> str:
    """Linha do memorial e da Central."""
    if r.tipo == DESNIVEL:
        regra = "só a calculada" if r.sem_minima else "com a mínima da 17.3.5.2.1"
        return (f"{r.tipo}: m_d = {fx._n(r.md)} kN·m/m do negativo da laje, d = {fx._n(r.d * 100, 1)} cm, "
                f"As = {fx._n(r.area)} cm²/m por ramo (flexão da alma por metro, {regra}; procedimento França 9504, "
                "D-1167)")
    regra = "só a mínima (gancho com inversão pequena)" if r.so_minima else "flexão simples por metro"
    return (f"{r.tipo}: m_d = {fx._n(r.md)} kN·m/m (m_k = {fx._n(r.mk)}), d = {fx._n(r.d * 100, 1)} cm, "
            f"As = {fx._n(r.area)} cm²/m por ramo ({regra}; D-1163)")


# chave do critério → campo de `ParametrosAcaoLocal` (`criterios.catalogo.vigas`)
CRITERIOS = {f"vigas_acao_local_{k}": k for k in (
    "balancim_forca", "balancim_braco", "balancim_espacamento", "gancho_forca", "gancho_largura_max",
    "gancho_inversao_minima", "gancho_inversao_maxima", "impacto_forca", "gama_balancim", "gama_gancho",
    "gama_impacto", "bw_minimo", "h_laje_minimo", "s_minimo_estribo", "laje_reto_minimo")}


def parametros(valor) -> ParametrosAcaoLocal:
    """Os parâmetros pelos critérios; `valor(chave)` dá o valor efetivo (interno: kN, m)."""
    return ParametrosAcaoLocal(**{campo: float(valor(chave)) for chave, campo in CRITERIOS.items()})
