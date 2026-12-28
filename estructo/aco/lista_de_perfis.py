"""MET.21g (pedido do Eng. Rodrigo, 25/12/2026, como no CYPE 3D): o aproveitamento de cada perfil da mesma família na peça escolhida.

Todos os perfis são verificados com os esforços do pórtico de agora (o peso e a rigidez do perfil novo só entram quando o edifício é
processado de novo). A conta de cada um é a de `verificacao_edificio`. Sem Qt; nada muda no modelo aqui."""
from __future__ import annotations

from dataclasses import dataclass

from estructo.aco import troca_perfis as tp
from estructo.aco import verificacao_edificio as ve
from estructo.aco.concentrada_no_patamar import SOMA
from estructo.aco.forca_na_borda import FLECHA_DE_LADO, NO_ALTO
from estructo.modelo import perfis_metalicos as pf

ESBELTEZ, FLECHAS = "Esbeltez", ("Flecha", FLECHA_DE_LADO, NO_ALTO)


@dataclass(frozen=True)
class PerfilDaLista:
    """O pior de todas as peças do grupo em cada coluna; None quando a verificação não existe na peça."""
    perfil: str
    massa: float                            # kg/m
    altura: float                           # mm
    resistencia: float | None = None
    esbeltez: float | None = None
    flecha: float | None = None
    governa: str = ""
    motivo: str = ""                        # por que não foi verificado

    @property
    def aproveitamento(self) -> float | None:
        return max((v for v in (self.resistencia, self.esbeltez, self.flecha) if v is not None), default=None)

    @property
    def passa(self) -> bool:
        return not self.motivo and (self.aproveitamento or 0.0) <= 1.0 + 1e-6


def verificador(projeto, edificio, checar=None) -> ve.Verificador:
    """O pórtico de agora com os esforços prontos, para listar quantas peças se quiser."""
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    return ve.Verificador(projeto, edificio, portico_resolvido(projeto, edificio, "perfis de aço", extras=False), checar)


def grupos_da_peca(edificio, elemento_id: str) -> list[tp.Grupo]:
    """Um grupo por perfil que a peça tem hoje: o pilar com lances de perfis diferentes tem mais de um."""
    return tp.montar_grupos(edificio, tp.POR_PECA, {elemento_id})


def _do_perfil(v: ve.Verificador, pecas: list[int], p: pf.Perfil) -> PerfilDaLista:
    colunas: dict[str, float] = {}
    pior = None
    for k in pecas:
        r = v.com_concentrada(k, p.nome)
        if not r.verificado:
            return PerfilDaLista(p.nome, p.massa, p.h, motivo=r.motivo)
        for x in r.verificacoes:
            chave = "esbeltez" if x.nome == ESBELTEZ else "flecha" if x.nome in (*FLECHAS, ve.MOVIMENTO) else "resistencia"
            colunas[chave] = max(colunas.get(chave, 0.0), x.aproveitamento)
            if pior is None or x.aproveitamento > pior.aproveitamento:
                pior = x
    return PerfilDaLista(p.nome, p.massa, p.h, **colunas, governa=pior.nome + (SOMA if SOMA in pior.combinacao else "") if pior is not None else "")


def listar(v: ve.Verificador, grupo: tp.Grupo, avisar=None) -> list[PerfilDaLista]:
    """Os perfis da família do perfil de agora, do mais leve ao mais pesado. Vazia se a peça está fora do pórtico."""
    pecas = tp._pecas_do_grupo(v, grupo)  # noqa: SLF001
    if not pecas:
        return []
    candidatos = tp._candidatos(grupo.atual, None, bool(tp.recebem_pares(v._edificio) & set(grupo.alvos)))  # noqa: SLF001
    saida = []
    for n, p in enumerate(candidatos, 1):
        if avisar is not None:
            avisar(n, len(candidatos), p.nome)
        saida.append(_do_perfil(v, pecas, p))
    return saida


def trocas(grupo: tp.Grupo, perfil: str) -> list[dict]:
    """O argumento de `barras_de_aco.trocar_perfis` para pôr `perfil` nas peças do grupo."""
    return [{"id": i, "perfil": perfil, **({"pavimentos": list(plantas)} if plantas else {})} for i, plantas in grupo.alvos.items()]
