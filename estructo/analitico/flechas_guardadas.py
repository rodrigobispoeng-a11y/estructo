"""VE.4 (16/12/2026): as flechas da grelha do pavimento (`flechas_grelha.calcular`, a grelha não linear) calculadas uma
vez e guardadas enquanto o modelo não mudar.

Pedido do Eng. Rodrigo (16/12 15h54 UTC): «a grelha não linear fica sendo refeita toda vez que tento verificar a
flecha; o resultado deveria ser processado só uma vez e o resultado armazenado, se não houver mudança». Antes, o
botão «Flechas» do visualizador de esforços guardava o resultado só na própria janela: cada janela nova (Grelha ELS da
pasta do pavimento, o visualizador aberto de novo) refazia o processamento do pavimento e a grelha não linear.

Guardado por conteúdo exato (o mesmo critério do pórtico do último global, RR.12): a chave é o pickle do modelo que a
análise lê (`memoria_global.conteudo_do_modelo`), o pavimento e a ocorrência; qualquer mudança no modelo, nos
critérios ou nos materiais muda a chave e a conta se refaz. Na sessão, num dicionário; em disco, na pasta da memória
do global (com a impressão do código: programa novo não lê o resultado do antigo), para a obra aberta de novo.
Sem Qt."""
from __future__ import annotations

import hashlib
import pickle

from estructo import memoria_global as mg

FLECHAS = "flechas"
MAXIMO_EM_DISCO = 512 * 2**20          # bytes do pickle; acima disso fica só na sessão
_SESSAO: dict[str, object] = {}
_SESSAO_MAXIMO = 8


def _chaves(projeto, edificio, pavimento_id: str, ocorrencia: int, conteudo: bytes | None = None) -> tuple[str | None, str | None]:
    """(chave da sessão, chave do disco); (None, None) quando o modelo não se converte (calcula sem guardar)."""
    if conteudo is None:
        conteudo = mg.conteudo_do_modelo(projeto, edificio)
    if conteudo is None:
        return None, None
    extra = pickle.dumps((FLECHAS, pavimento_id, int(ocorrencia)), protocol=5)
    sessao = hashlib.sha256(extra + conteudo).hexdigest()
    return sessao, mg.chave(FLECHAS, conteudo, pavimento_id, int(ocorrencia))


def _ler_disco(k: str | None):
    if k is None:
        return None
    try:
        with open(mg.arquivo(k, FLECHAS), "rb") as f:
            if f.read(len(mg.FORMATO)) != mg.FORMATO or f.readline().rstrip(b"\n") != k.encode():
                return None
            return pickle.load(f)
    except Exception:                    # noqa: BLE001 (ausente, truncado, ilegível: recalcula)
        return None


def _gravar_disco(k: str | None, fl) -> bool:
    if k is None:
        return False
    try:
        dados = mg._pickle_que_volta_igual(fl, MAXIMO_EM_DISCO, cabe_na_memoria=True)
        if dados is None:
            return False
        return mg._gravar(mg.arquivo(k, FLECHAS), [mg.FORMATO + k.encode() + b"\n", dados])
    except Exception:                    # noqa: BLE001
        return False


def _guardar_sessao(k: str, fl) -> None:
    _SESSAO.pop(k, None)
    _SESSAO[k] = fl
    while len(_SESSAO) > _SESSAO_MAXIMO:
        _SESSAO.pop(next(iter(_SESSAO)))


def guardadas(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, conteudo: bytes | None = None):
    """As flechas guardadas do modelo como está agora (sessão ou disco), ou None. `conteudo`: o de
    `memoria_global.conteudo_do_modelo` deste instante, de quem pergunta por vários pavimentos seguidos (R.14)."""
    k_sessao, k_disco = _chaves(projeto, edificio, pavimento_id, ocorrencia, conteudo)
    if k_sessao is None:
        return None
    if k_sessao in _SESSAO:
        return _SESSAO[k_sessao]
    fl = _ler_disco(k_disco)
    if fl is not None:
        _guardar_sessao(k_sessao, fl)
    return fl


def calcular(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, calcular_=None):
    """As flechas do pavimento: as guardadas, se o modelo não mudou; senão `calcular_` (padrão:
    `flechas_grelha.calcular`), guardadas na sessão e em disco. O objeto é o mesmo para quem pedir de novo: quem o
    altera (a verificação mostrada, `atual`) deve escolher a sua antes de usar."""
    k_sessao, k_disco = _chaves(projeto, edificio, pavimento_id, ocorrencia)
    if k_sessao is not None:
        if k_sessao in _SESSAO:
            return _SESSAO[k_sessao]
        fl = _ler_disco(k_disco)
        if fl is not None:
            _guardar_sessao(k_sessao, fl)
            return fl
    if calcular_ is None:
        from estructo.analitico import flechas_grelha as fg
        calcular_ = fg.calcular
    fl = calcular_(projeto, edificio, pavimento_id, ocorrencia)
    if k_sessao is not None and fl is not None:
        _guardar_sessao(k_sessao, fl)
        _gravar_disco(k_disco, fl)
    return fl


def esquecer() -> None:
    """Esvazia a memória da sessão (testes)."""
    _SESSAO.clear()
