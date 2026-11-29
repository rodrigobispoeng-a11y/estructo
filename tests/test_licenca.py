"""G15.2 (D-920): licença online. Oráculos:
- Ed25519: vetores TEST 1, 2 e 3 da RFC 8032 (seção 7.1), chave pública e assinatura;
- interoperabilidade: comprovante emitido pelo código do site EstructoCalc (`app/licenca_estructo.py`, 29/11/2026) com
  a semente do TEST 1, copiado literalmente abaixo;
- regras de validade escritas à mão a partir da D-920 (30 dias sem internet, leitura e emissão depois).
"""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timedelta

import pytest

from estructo.licenca import armazenamento, cliente, comprovante, ed25519, maquina, modo
from estructo.licenca.comprovante import Estado, Modo
from estructo.licenca.servico import Licenca

# RFC 8032, 7.1: (semente, chave pública, mensagem, assinatura)
VETORES = (
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
     "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
)
SEMENTE = bytes.fromhex(VETORES[0][0])
PUBLICA_B64 = base64.b64encode(bytes.fromhex(VETORES[0][1])).decode()
MAQ = "a" * 64

# emitido pelo site (app/licenca_estructo.assinar) com a semente do TEST 1, 29/11/2026
DO_SITE = json.loads('{"dados": {"v": 1, "produto": "estructo", "usuario_id": "u1", "email": "eng@exemplo.com", '
                     '"maquina": "' + MAQ + '", "nome_maquina": "PREDATOR Ç", "plano": "mensal", '
                     '"emitido_em": "2026-11-29T02:00:00Z", "valido_ate": "2026-12-29T02:00:00Z", '
                     '"assinatura_ate": "2026-12-31"}, "assinatura": "zbgkze4BG3CzYS/B8IvoesNJR11GxlzauDr8gNisvZ8'
                     'Puuwgu3bSjSxx5TuBigREFQeNRwh6ljdM644x0z2BBw=="}')


def _assinar(semente: bytes, mensagem: bytes) -> bytes:
    """Assinatura Ed25519 da RFC 8032, 5.1.6, só para os testes (o Estructo não assina). Conferida pelo TEST 1."""
    h = hashlib.sha512(semente).digest()
    a = int.from_bytes(h[:32], "little") & ((1 << 254) - 8) | (1 << 254)
    publica = ed25519._codificar(ed25519._multiplicar(a, ed25519.B))
    r = int.from_bytes(hashlib.sha512(h[32:] + mensagem).digest(), "little") % ed25519.L
    rr = ed25519._codificar(ed25519._multiplicar(r, ed25519.B))
    k = int.from_bytes(hashlib.sha512(rr + publica + mensagem).digest(), "little") % ed25519.L
    return rr + ((r + k * a) % ed25519.L).to_bytes(32, "little")


def _envelope(**dados) -> dict:
    base = {"v": 1, "produto": "estructo", "usuario_id": "u1", "email": "eng@exemplo.com", "maquina": MAQ,
            "nome_maquina": "PREDATOR", "plano": "mensal", "emitido_em": "2026-11-29T02:00:00Z",
            "valido_ate": "2026-12-29T02:00:00Z", "assinatura_ate": None}
    base.update(dados)
    return {"dados": base, "assinatura": base64.b64encode(_assinar(SEMENTE, comprovante.canonico(base))).decode()}


def _t(texto: str) -> datetime:
    return comprovante.instante(texto)


@pytest.mark.parametrize("semente,publica,mensagem,assinatura", VETORES)
def test_ed25519_vetores_da_rfc_8032(semente, publica, mensagem, assinatura):
    pk, msg, sig = bytes.fromhex(publica), bytes.fromhex(mensagem), bytes.fromhex(assinatura)
    assert ed25519.publica_da_semente(bytes.fromhex(semente)) == pk
    assert ed25519.conferir(pk, msg, sig)
    assert _assinar(bytes.fromhex(semente), msg) == sig
    assert not ed25519.conferir(pk, msg + b"x", sig)
    adulterada = bytearray(sig)
    adulterada[40] ^= 1
    assert not ed25519.conferir(pk, msg, bytes(adulterada))


def test_ed25519_recusa_s_fora_da_ordem_e_tamanhos_errados():
    pk, _, sig = bytes.fromhex(VETORES[0][1]), b"", bytes.fromhex(VETORES[0][3])
    s = int.from_bytes(sig[32:], "little") + ed25519.L          # mesma classe mod L, mas S ≥ L (RFC 8032, 5.1.7)
    assert not ed25519.conferir(pk, b"", sig[:32] + s.to_bytes(32, "little"))
    assert not ed25519.conferir(pk[:31], b"", sig) and not ed25519.conferir(pk, b"", sig[:63])


def test_comprovante_emitido_pelo_site_confere_no_estructo():
    dados = comprovante.conferir(DO_SITE, PUBLICA_B64)
    assert dados["nome_maquina"] == "PREDATOR Ç"
    adulterado = json.loads(json.dumps(DO_SITE))
    adulterado["dados"]["valido_ate"] = "2027-12-29T02:00:00Z"
    with pytest.raises(comprovante.ComprovanteInvalido):
        comprovante.conferir(adulterado, PUBLICA_B64)


def test_situacao_trinta_dias_sem_internet_e_depois_leitura():
    s = comprovante.situacao(_envelope(), chave_publica_b64=PUBLICA_B64, maquina=MAQ,
                             agora=_t("2026-12-20T12:00:00Z"))
    assert s.estado == Estado.ATIVA and s.modo == Modo.COMPLETO and s.dias_restantes == 8
    s = comprovante.situacao(_envelope(), chave_publica_b64=PUBLICA_B64, maquina=MAQ,
                             agora=_t("2026-12-29T02:00:01Z"))
    assert s.estado == Estado.VENCIDA and s.modo == Modo.LEITURA


def test_relogio_atrasado_nao_estende_a_licenca():
    s = comprovante.situacao(_envelope(), chave_publica_b64=PUBLICA_B64, maquina=MAQ,
                             agora=_t("2026-12-01T00:00:00Z"), ultima_vista=_t("2027-01-05T00:00:00Z"))
    assert s.estado == Estado.VENCIDA


def test_outro_computador_assinatura_falsa_sem_ativacao():
    kw = {"chave_publica_b64": PUBLICA_B64, "agora": _t("2026-12-01T00:00:00Z")}
    assert comprovante.situacao(_envelope(), maquina="b" * 64, **kw).estado == Estado.INVALIDA
    falso = _envelope()
    falso["dados"]["plano"] = "escritorio"
    assert comprovante.situacao(falso, maquina=MAQ, **kw).estado == Estado.INVALIDA
    outro_produto = _envelope(produto="fundacalc")
    assert comprovante.situacao(outro_produto, maquina=MAQ, **kw).estado == Estado.INVALIDA
    assert comprovante.situacao(None, maquina=MAQ, **kw).modo == Modo.LEITURA
    assert comprovante.situacao({"lixo": 1}, maquina=MAQ, **kw).estado == Estado.INVALIDA


def test_nao_ligada_e_dispensada_abrem_completo():
    kw = {"maquina": MAQ, "agora": _t("2026-12-01T00:00:00Z")}
    assert comprovante.situacao(None, chave_publica_b64="", **kw).estado == Estado.NAO_LIGADA
    assert comprovante.situacao(None, chave_publica_b64=PUBLICA_B64, exigir=False, **kw).modo == Modo.COMPLETO


def test_id_da_maquina_e_hash_estavel():
    assert maquina.id_maquina("GUID-1") == maquina.id_maquina("GUID-1") != maquina.id_maquina("GUID-2")
    assert len(maquina.id_maquina()) == 64 and "GUID" not in maquina.id_maquina("GUID-1")


class SiteFalso:
    """O site respondendo como `estructocalc-site/app/licenca_estructo.py` (assinado com a semente do TEST 1)."""

    def __init__(self, agora):
        self.agora, self.liberadas, self.fora_do_ar, self.recusar = agora, [], False, None

    def _comprovante(self, m):
        e = self.agora()
        return _envelope(maquina=m, emitido_em=e.strftime(comprovante.FORMATO_INSTANTE),
                         valido_ate=(e + timedelta(days=30)).strftime(comprovante.FORMATO_INSTANTE))

    def ativar(self, email, senha, m, nome, versao):
        if senha != "certa":
            raise cliente.Recusado(401, "E-mail ou senha incorretos.")
        return {"comprovante": self._comprovante(m), "token": "T" * 43}

    def renovar(self, m, token, versao):
        if self.fora_do_ar:
            raise cliente.SemConexao("sem internet")
        if self.recusar:
            raise cliente.Recusado(403, self.recusar)
        return {"comprovante": self._comprovante(m)}

    def liberar(self, m, token):
        self.liberadas.append(m)
        return {"ok": True}


def _licenca(tmp_path, relogio, site=None):
    site = site or SiteFalso(lambda: relogio[0])
    return Licenca(pasta=tmp_path, chave_publica=PUBLICA_B64, exigir=True, id_maquina=MAQ, nome_maquina="PC",
                   versao="0.1.900", agora=lambda: relogio[0], cliente_site=site), site


def test_ativar_renovar_offline_e_liberar(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    assert lic.situacao().estado == Estado.SEM_ATIVACAO
    with pytest.raises(cliente.Recusado):
        lic.ativar("eng@exemplo.com", "errada")
    assert lic.ativar(" eng@exemplo.com ", "certa").estado == Estado.ATIVA
    assert "certa" not in (tmp_path / armazenamento.NOME).read_text(encoding="utf-8")   # senha nunca é guardada
    # nova abertura 20 dias depois, sem internet: vale o comprovante guardado
    relogio[0] += timedelta(days=20)
    site.fora_do_ar = True
    lic2, _ = _licenca(tmp_path, relogio, site)
    assert lic2.renovar() is None and lic2.registrar_abertura().estado == Estado.ATIVA
    # 31 dias sem internet: leitura e emissão
    relogio[0] += timedelta(days=11)
    assert _licenca(tmp_path, relogio, site)[0].situacao().modo == Modo.LEITURA
    # internet de volta: renovação silenciosa devolve o modo completo
    site.fora_do_ar = False
    lic3, _ = _licenca(tmp_path, relogio, site)
    assert lic3.renovar().estado == Estado.ATIVA and lic3.situacao().dias_restantes == 30
    lic3.liberar()
    assert site.liberadas == [MAQ] and lic3.situacao().estado == Estado.SEM_ATIVACAO
    assert not (tmp_path / armazenamento.NOME).exists()


def test_assinatura_encerrada_no_site_mantem_o_comprovante_ate_vencer(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    lic.ativar("eng@exemplo.com", "certa")
    site.recusar = "Assinatura vencida."
    with pytest.raises(cliente.Recusado):
        lic.renovar()
    assert lic.situacao().estado == Estado.ATIVA            # nunca trava antes do fim da tolerância


def test_resposta_adulterada_do_site_nao_e_gravada(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    lic.ativar("eng@exemplo.com", "certa")
    antes = (tmp_path / armazenamento.NOME).read_text(encoding="utf-8")
    site._comprovante = lambda m: {**_envelope(maquina=m), "assinatura": base64.b64encode(b"\0" * 64).decode()}
    with pytest.raises(comprovante.ComprovanteInvalido):
        lic.renovar()
    assert (tmp_path / armazenamento.NOME).read_text(encoding="utf-8") == antes


def test_arquivo_local_corrompido_pede_ativacao_sem_erro(tmp_path):
    (tmp_path / armazenamento.NOME).write_text("{não é json", encoding="utf-8")
    relogio = [_t("2026-11-29T03:00:00Z")]
    assert _licenca(tmp_path, relogio)[0].situacao().estado == Estado.SEM_ATIVACAO


def test_cliente_traduz_erros_http(monkeypatch):
    import io
    import urllib.error

    def abrir_com(codigo, corpo):
        def abrir(pedido, timeout):
            assert pedido.full_url.endswith("/api/estructo/licenca/ativar") and timeout == cliente.TEMPO_LIMITE
            raise urllib.error.HTTPError(pedido.full_url, codigo, "x", {}, io.BytesIO(corpo))
        return abrir

    with pytest.raises(cliente.Recusado) as erro:
        cliente.ativar("e", "s", MAQ, "PC", "v", abrir=abrir_com(409, b'{"erro": "limite", "maquinas": []}'))
    assert erro.value.status == 409 and str(erro.value) == "limite"
    with pytest.raises(cliente.SemConexao):
        cliente.ativar("e", "s", MAQ, "PC", "v", abrir=abrir_com(503, b"{}"))

    def sem_rede(pedido, timeout):
        raise urllib.error.URLError("sem rede")
    with pytest.raises(cliente.SemConexao):
        cliente.renovar(MAQ, "t", "v", abrir=sem_rede)
    monkeypatch.setenv("ESTRUCTO_LICENCA_URL", "http://localhost:8000/")
    assert cliente.url_base() == "http://localhost:8000"


def test_modo_leitura_libera_abrir_ver_emitir_e_bloqueia_edicao():
    for livre in ("projeto.abrir", "projeto.salvar", "programa.licenca", "ver.vista3d", "etapa.7",
                  "documentacao.exportar", "documentacao.memorial", "bim.exportar_ifc"):
        assert modo.livre_em_leitura(livre), livre
    for preso in ("modelagem.pilar", "analise.processar", "editar.mover", "projeto.novo", "projeto.materiais",
                  "dimensionamento.vigas", "documentacao.gerar_detalhamento"):
        assert not modo.livre_em_leitura(preso), preso
