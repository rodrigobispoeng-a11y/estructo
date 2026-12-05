"""T.10: aceite do gate G11T (PLANEJAMENTO 13.8) num edifício do TQS, da importação à emissão.

Faz, sem tela e sem gravar nada na pasta do TQS, o caminho que o Eng. Rodrigo faria no programa, medindo o tempo:
1. «TQS › Importar do TQS» (`tqs.edificio_pasta.ler_pasta` + `importar`, com as armaduras dos DWGs, a reserva pelo
   DXF e as tabelas de ferros);
2. «TQS › Conferir a fôrma» (`tqs.formas_dxf.conferir_edificio`);
3. «Detalhar» (`aplicacoes.detalhar.detalhar`) de pilares, vigas, lajes, blocos e sapatas;
4. os números do aceite (`tqs.aceite`): diferenças de fôrma, origem da armadura e fração na reserva por tipo, posições
   contra a tabela de ferros do TQS, peso por elemento e por bitola da prancha;
5. emissão em DXF e PDF das folhas de um pavimento (fôrma, armação de vigas e de lajes) e, se houver, da fundação
   (`desenho.emitir.emitir`), com o tempo e o número de ações do roteiro.

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/aceite_g11t.py <pasta do edifício no TQS> <pasta de saída> [--pavimento NOME] [--fck 25]
Grava em <saída>: aceite.md (relatório), aceite.json (números) e emissao/ (DXF e PDF). Os arquivos de saída têm dados
do edifício real: nunca vão para o repositório (CLAUDE.md), só para `privado/`.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TIPOS_DETALHAR = ("pilares", "vigas", "lajes", "blocos", "sapatas")

# Roteiro de ações na tela, da importação à emissão de um pavimento (contagem do roteiro, não de cliques gravados):
# cada linha é (ação, quantas). «Puxar» conta a escolha dos detalhes do pavimento e o OK.
ROTEIRO = (("TQS › Importar do TQS: escolher a pasta e OK na conferência das plantas", 2),
           ("TQS › Conferir a fôrma: Conferir", 1),
           ("Detalhar (processamento) e OK", 2),
           ("Nova folha de fôrmas do pavimento (título, conteúdo, formato, OK)", 2),
           ("Nova folha de armação de vigas e Puxar os detalhes do pavimento", 3),
           ("Nova folha de armação de lajes e Puxar os detalhes do pavimento", 3),
           ("Nova folha de armação de fundações e Puxar", 3),
           ("Nova folha de armação de pilares e Puxar", 3),
           ("Emitir: escolher as folhas, DXF e PDF, OK e confirmar a armadura do TQS", 3))


def _log(texto: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def _maquina() -> dict:
    return {"nome": platform.node(), "sistema": platform.platform(), "python": platform.python_version(),
            "processadores": os.cpu_count()}


def _pavimento_da_emissao(edificio, nome: str | None):
    if nome:
        pav = next((p for p in edificio.pavimentos if p.nome.upper() == nome.upper()), None)
        if pav is None:
            raise SystemExit(f"pavimento {nome} não existe: {[p.nome for p in edificio.pavimentos]}")
        return pav
    # sem escolha: o pavimento com mais vigas com armadura do TQS
    return max(edificio.pavimentos, key=lambda p: sum(1 for v in p.vigas if getattr(v, "armadura_tqs", None)))


def _gravar_planta(edificio):
    from estructo.desenho import config_dwg as cdw
    from estructo.desenho import esquema_plotagem as ep
    from estructo_ui.planta import exportar_dxf as ex
    from estructo_ui.planta.vista import VistaPlanta

    def gravar(pavimento_id, caminho_dxf):
        v = VistaPlanta()
        v.carregar(edificio, pavimento_id)
        try:
            config = cdw.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
        except (ep.EsquemaInvalido, cdw.ConfigDwgInvalida):
            config = cdw.padrao()
        ex.exportar_planta_formas(v, caminho_dxf, config, None)
        return v.escala_vista
    return gravar


def _folhas(edificio, pav) -> list:
    """Folhas do pavimento (fôrma, vigas, lajes) e da fundação, com os detalhes puxados (com as continuações)."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    novas = [em.Folha(f"Fôrma {pav.nome}", "Formas", "A1", pav.id)]
    edificio.folhas.append(novas[0])
    grupos = (("Armação de vigas", "armadura_viga", pav.id), ("Armação de lajes", "armadura_laje", pav.id),
              ("Armação de fundações", "armadura_fundacao", None), ("Armação de pilares", "armadura_pilar", None))
    for conteudo, tipo, pav_id in grupos:
        ids = [d.id for d in edificio.documentos if d.tipo == tipo and (pav_id is None or d.pavimento_id == pav_id)]
        if not ids:
            continue
        f = em.Folha(f"{conteudo} {pav.nome if pav_id else ''}".strip(), conteudo, "A1", pav_id or "")
        edificio.folhas.append(f)
        r = ad.puxar_com_continuacao(edificio, f.id, ids)
        edificio.folhas += r.novas                    # como a tela: põe as folhas novas e executa a diferença
        cm.aplicar(edificio, r.diferenca)
        novas += [f, *r.novas]
        if r.nao_couberam:
            print(f"{conteudo}: {len(r.nao_couberam)} detalhe(s) não couberam nem em A0", flush=True)
    return novas


def aceitar(pasta_tqs: str, saida: str, pavimento: str | None = None, fck: float = 25.0) -> dict:
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])

    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import emitir as emt
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    from estructo.tqs import aceite as ac
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.formas_dxf import conferir_edificio

    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    tempos: dict[str, float] = {}

    _log(f"importando {pasta_tqs}")
    t = time.perf_counter()
    lido = ep.ler_pasta(pasta_tqs)
    edificio, avisos = ep.importar(lido, fck)
    tempos["importar_s"] = time.perf_counter() - t
    projeto = Projeto(obra=Obra(f"Aceite G11T: {edificio.nome}", autores=["Eng. Rodrigo"]), edificios=[edificio])

    _log("conferindo a fôrma")
    t = time.perf_counter()
    plantas, avisos_forma = conferir_edificio(edificio, pasta_tqs)
    tempos["conferir_forma_s"] = time.perf_counter() - t

    _log("detalhando")
    t = time.perf_counter()
    r = dtl.detalhar(projeto, edificio, TIPOS_DETALHAR)
    cm.aplicar(edificio, r.diferenca)
    tempos["detalhar_s"] = time.perf_counter() - t

    _log("contando")
    cob = ac.cobertura(edificio)
    pos, sem_tabela = ac.posicoes(edificio)
    bit, incompletas = ac.pranchas(edificio)
    fp = ac.formas(plantas)

    pav = _pavimento_da_emissao(edificio, pavimento)
    _log(f"emitindo {pav.nome}")
    t = time.perf_counter()
    folhas = _folhas(edificio, pav)
    tempos["montar_folhas_s"] = time.perf_counter() - t
    t = time.perf_counter()
    re = emt.emitir(projeto, edificio, [f.id for f in folhas], destino / "emissao", time.strftime("%d/%m/%Y"),
                    gravar_planta=_gravar_planta(edificio))
    if any("não cabe na folha" in a for a in re.avisos):    # a planta maior que a A1: a folha de fôrma vai para A0
        folhas[0].formato = "A0"
        re = emt.emitir(projeto, edificio, [f.id for f in folhas], destino / "emissao", time.strftime("%d/%m/%Y"),
                        gravar_planta=_gravar_planta(edificio))
    tempos["emitir_s"] = time.perf_counter() - t

    acoes = sum(n for _a, n in ROTEIRO)
    total = sum(tempos.values())
    medidas = {
        "Máquina": f"{platform.node()} ({os.cpu_count()} processadores lógicos)",
        "Pavimento emitido": pav.nome,
        "Folhas emitidas": f"{len(re.emitidas)} de {len(folhas)}: " + ", ".join(f.titulo for f in folhas),
        "Arquivos": ", ".join(Path(a).name for a in re.arquivos) or "nenhum",
        "Avisos da emissão": " | ".join(re.avisos) or "nenhum",
        "Tempo (importar, conferir a fôrma, detalhar o edifício, montar as folhas, emitir)":
            ", ".join(f"{v:.1f} s" for v in tempos.values()).replace(".", ",") + f"; total {total:.1f} s".replace(".", ","),
        "Ações do roteiro": f"{acoes} (" + "; ".join(f"{a}: {n}" for a, n in ROTEIRO) + ")",
    }
    texto = ac.relatorio(edificio.nome, fp, cob, pos, sem_tabela, bit, incompletas, medidas,
                         [*avisos, *avisos_forma, *r.avisos])
    (destino / "aceite.md").write_text(texto, encoding="utf-8")
    numeros = {
        "maquina": _maquina(), "pasta": str(pasta_tqs), "edificio": edificio.nome, "tempos": tempos, "acoes": acoes,
        "formas": {f.planta: {"diferencas": f.diferencas, "conferidos": f.conferidos, "erro": f.erro} for f in fp},
        "cobertura": {k: {"total": c.total, "dwg": c.dwg, "dxf_ferros": c.dxf_ferros, "reserva": c.reserva,
                          "sem": len(c.sem), "fracao_reserva": c.fracao_reserva} for k, c in cob.items()},
        "posicoes": {"elementos": len(pos), "sem_divergencia": sum(1 for p in pos if not p.divergentes),
                     "posicoes": sum(p.posicoes for p in pos), "divergentes": sum(p.divergentes for p in pos),
                     "sem_tabela": len(sem_tabela)},
        "bitolas": {"linhas": len(bit), "conferem": sum(1 for b in bit if b.confere), "incompletas": len(incompletas)},
        "emissao": {"arquivos": [Path(a).name for a in re.arquivos], "avisos": re.avisos},
    }
    (destino / "aceite.json").write_text(json.dumps(numeros, ensure_ascii=False, indent=1), encoding="utf-8")
    _log(f"gravado em {destino}")
    return numeros


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta_tqs")
    ap.add_argument("saida")
    ap.add_argument("--pavimento")
    ap.add_argument("--fck", type=float, default=25.0)
    a = ap.parse_args(argv)
    n = aceitar(a.pasta_tqs, a.saida, a.pavimento, a.fck)
    print(json.dumps({k: n[k] for k in ("tempos", "cobertura", "posicoes", "bitolas")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
