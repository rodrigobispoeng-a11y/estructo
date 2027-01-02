"""G15.2 e G15.4 (D-920, D-923): licença online. Oráculos:
- Ed25519: vetores TEST 1, 2 e 3 da RFC 8032 (seção 7.1), chave pública e assinatura;
- interoperabilidade: comprovante emitido pelo código do site EstructoCalc (`app/licenca_estructo.py`, 29/11/2026) com
  a semente do TEST 1, copiado literalmente abaixo;
- regras de validade escritas à mão a partir da D-923 (24 horas sem internet, teste de 15 dias, um computador por vez).
"""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timedelta

import pytest

from estructo.licenca import (
    armazenamento,
    cliente,
    comprovante,
    ed25519,
    maquina,
    modo,
    servico,
)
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


# comprovante v2 (D-923), emitido pelo site com a mesma semente em 02/01/2027
DO_SITE_V2 = {
    "dados": {"v": 2, "produto": "estructo", "serie": "EST-7KQM-4XTB-9RWP", "email": "eng@exemplo.com", "maquina": MAQ,
              "nome_maquina": "PREDATOR Ç", "emitido_em": "2027-01-02T12:00:00Z", "valido_ate": "2027-01-03T12:00:00Z",
              "licenca_ate": "2027-12-31"},
    "assinatura": "HAXUKEdaOpgddJaSTBW9EXmVEL0kdgF/7XGHTsGXfB9pWdqIYlGsSrBIaR5SWOVLtB/phR/qNrxX/ZaPT48UAw=="}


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
    """Comprovante v2, com os campos do site (D-923)."""
    base = {"v": 2, "produto": "estructo", "serie": "EST-7KQM-4XTB-9RWP", "email": "eng@exemplo.com", "maquina": MAQ,
            "nome_maquina": "PREDATOR", "emitido_em": "2026-11-29T02:00:00Z", "valido_ate": "2026-11-30T02:00:00Z",
            "licenca_ate": None}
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
    s = comprovante.situacao(DO_SITE_V2, chave_publica_b64=PUBLICA_B64, maquina=MAQ, agora=_t("2027-01-03T00:00:00Z"))
    assert s.estado == Estado.ATIVA and s.restante == timedelta(hours=12)
    adulterado = json.loads(json.dumps(DO_SITE))
    adulterado["dados"]["valido_ate"] = "2027-12-29T02:00:00Z"
    with pytest.raises(comprovante.ComprovanteInvalido):
        comprovante.conferir(adulterado, PUBLICA_B64)


def test_situacao_24_horas_sem_internet_e_depois_para():
    kw = {"chave_publica_b64": PUBLICA_B64, "maquina": MAQ}
    s = comprovante.situacao(_envelope(), agora=_t("2026-11-29T21:00:00Z"), **kw)
    assert s.estado == Estado.ATIVA and s.modo == Modo.COMPLETO and s.restante == timedelta(hours=5)
    s = comprovante.situacao(_envelope(), agora=_t("2026-11-30T02:00:01Z"), **kw)
    assert s.estado == Estado.VENCIDA and s.modo == Modo.LEITURA and "24 horas" in s.motivo


def test_teste_de_15_dias():
    kw = {"chave_publica_b64": PUBLICA_B64, "maquina": MAQ}
    teste = _envelope(serie=None, teste=True, valido_ate="2026-12-14T02:00:00Z")          # 29/11 + 15 dias
    s = comprovante.situacao(teste, agora=_t("2026-12-13T02:00:00Z"), **kw)
    assert s.teste and s.modo == Modo.COMPLETO and s.restante == timedelta(days=1)
    s = comprovante.situacao(teste, agora=_t("2026-12-14T02:00:01Z"), **kw)
    assert s.estado == Estado.VENCIDA and "teste terminou" in s.motivo


def test_relogio_atrasado_nao_estende_a_licenca():
    kw = {"chave_publica_b64": PUBLICA_B64, "maquina": MAQ}
    s = comprovante.situacao(_envelope(), agora=_t("2026-11-29T03:00:00Z"), relogio_atrasado=True, **kw)
    assert s.estado == Estado.INVALIDA
    s = comprovante.situacao(_envelope(), agora=_t("2026-11-01T00:00:00Z"), **kw)            # conta da emissão
    assert s.restante == timedelta(hours=24)


def test_outro_computador_assinatura_falsa_sem_ativacao():
    kw = {"chave_publica_b64": PUBLICA_B64, "agora": _t("2026-11-29T12:00:00Z")}
    assert comprovante.situacao(_envelope(), maquina="b" * 64, **kw).estado == Estado.INVALIDA
    falso = _envelope()
    falso["dados"]["valido_ate"] = "2030-01-01T00:00:00Z"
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


def _smbios(uuid16: bytes) -> bytes:
    """Tabela escrita à mão pela DSP0134: BIOS (tipo 0, com textos), sistema (tipo 1, 27 bytes) e fim (tipo 127)."""
    bios = bytes([0, 24, 0, 0]) + bytes(20) + b"Fabricante\0V1\0\0"
    sistema = bytes([1, 27, 1, 0, 1, 2, 0, 0]) + uuid16 + bytes(3) + b"Acer\0Predator\0\0"
    return bios + sistema + bytes([127, 4, 2, 0, 0, 0])


def test_uuid_da_placa_sobrevive_a_formatar_o_computador():
    # exemplo da DSP0134, 7.2.1: 00112233-4455-6677-8899-AABBCCDDEEFF fica gravado como 33 22 11 00 55 44 77 66 88 99 ...
    gravado = bytes.fromhex("33221100554477668899aabbccddeeff")
    assert maquina.uuid_smbios(_smbios(gravado)) == "00112233-4455-6677-8899-aabbccddeeff"
    for sem_uuid in (bytes(16), b"\xff" * 16, bytes.fromhex("00020003000400050006000700080009")):
        assert maquina.uuid_smbios(_smbios(sem_uuid)) is None
    assert maquina.uuid_smbios(b"") is None and maquina.uuid_smbios(_smbios(gravado)[:50]) is None


SERIE = "EST-7KQM-4XTB-9RWP"


class SiteFalso:
    """O site respondendo como `estructocalc-site/app/licenca_estructo.py` (assinado com a semente do TEST 1), com uma
    licença. `aberta_em`: o outro computador a que ela está presa; `demora`: pedidos até ele parar (None: está sem internet)."""

    def __init__(self, agora, com_licenca=True):
        self.agora, self.fora_do_ar, self.recusar, self.aberta_em, self.fechados = agora, False, None, "", []
        self.demora = 0
        self.instaladas, self.com_licenca, self.teste = {}, com_licenca, "nao" if com_licenca else "disponivel"

    def _comprovante(self, m, horas=24, **mais):
        e = self.agora()
        return _envelope(maquina=m, emitido_em=e.strftime(comprovante.FORMATO_INSTANTE),
                         valido_ate=(e + timedelta(hours=horas)).strftime(comprovante.FORMATO_INSTANTE), **mais)

    def _resumo(self):
        if self.fora_do_ar:
            raise cliente.SemConexao("sem internet")
        pcs = [{"maquina": m, "nome": n, "em_uso": n == self.aberta_em} for m, n in self.instaladas.items()]
        linha = {"serie": SERIE, "status": "instalada" if pcs else "disponivel", "valido_ate": "2027-12-31", "computadores": pcs}
        return {"licencas": [linha] if self.com_licenca else [], "teste": self.teste}

    def _vez(self, assumir):
        if self.aberta_em and not (assumir and self.demora == 0):
            if assumir and self.demora:
                self.demora -= 1
            raise cliente.Recusado(409, f"Em uso no computador {self.aberta_em}.", {
                "codigo": "em_uso", "computador": self.aberta_em, "conectado": self.demora is not None,
                "livre_em": "2026-11-30T03:00:00Z"})
        self.aberta_em = ""

    def entrar(self, email, senha, m):
        if senha != "certa":
            raise cliente.Recusado(401, "E-mail ou senha incorretos.", {"codigo": "senha"})
        return {"sessao": "S", "email": email, **self._resumo()}

    def listar(self, sessao, m):
        return self._resumo()

    def instalar(self, sessao, serie, m, nome, versao, assumir):
        self._vez(assumir)
        self.instaladas[m] = nome
        return {"comprovante": self._comprovante(m), "token": "T" * 43, "licencas": self._resumo()["licencas"]}

    def testar(self, sessao, m, nome):
        if self.teste not in ("disponivel", "em_curso"):
            raise cliente.Recusado(403, "O teste já foi usado.", {"codigo": "teste"})
        return {"comprovante": self._comprovante(m, 15 * 24, serie=None, teste=True)}

    def desinstalar(self, sessao, serie, m):
        self.instaladas = {k: v for k, v in self.instaladas.items() if m and k != m}
        return {"licencas": self._resumo()["licencas"]}

    def renovar(self, m, token, versao, assumir, tempo):
        if self.fora_do_ar:
            raise cliente.SemConexao("sem internet")
        if self.recusar:
            raise cliente.Recusado(403, *self.recusar)
        self._vez(assumir)
        return {"comprovante": self._comprovante(m)}

    def fechar(self, m, token, tempo):
        if self.fora_do_ar:
            raise cliente.SemConexao("sem internet")
        self.fechados.append(m)
        return {}


def _licenca(tmp_path, relogio, site=None, **kw):
    site = site or SiteFalso(lambda: relogio[0], **kw)
    return Licenca(pasta=tmp_path, chave_publica=PUBLICA_B64, exigir=True, id_maquina=MAQ, nome_maquina="PC",
                   versao="0.1.900", agora=lambda: relogio[0], decorrido=lambda: 0.0, cliente_site=site), site


def _instalada(tmp_path, relogio):
    lic, site = _licenca(tmp_path, relogio)
    lic.entrar(" eng@exemplo.com ", "certa")
    assert lic.instalar(SERIE).estado == Estado.ATIVA
    return lic, site


def test_entrar_instalar_renovar_sem_internet_e_desinstalar(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    assert lic.situacao().estado == Estado.SEM_ATIVACAO
    with pytest.raises(cliente.Recusado):
        lic.entrar("eng@exemplo.com", "errada")
    lic, site = _instalada(tmp_path, relogio)
    assert lic.email == "eng@exemplo.com" and lic.licencas[0]["status"] == "instalada"
    assert "certa" not in (tmp_path / armazenamento.NOME).read_text(encoding="utf-8")   # senha nunca é guardada
    relogio[0] += timedelta(hours=23)                     # nova abertura, sem internet: vale o comprovante guardado
    site.fora_do_ar = True
    lic2, _ = _licenca(tmp_path, relogio, site)
    assert lic2.renovar() is None and lic2.registrar_abertura().estado == Estado.ATIVA
    relogio[0] += timedelta(hours=2)
    assert _licenca(tmp_path, relogio, site)[0].situacao().modo == Modo.LEITURA
    site.fora_do_ar = False                               # internet de volta: renova sem pedir a senha
    lic3, _ = _licenca(tmp_path, relogio, site)
    assert lic3.renovar().restante == timedelta(hours=24)
    lic3.entrar("eng@exemplo.com", "certa")
    assert lic3.desinstalar(SERIE, MAQ).estado == Estado.SEM_ATIVACAO and lic3.licencas[0]["status"] == "disponivel"
    assert not (tmp_path / armazenamento.NOME).exists()


def test_bloqueio_vale_na_hora_mas_recusa_de_proxy_nao(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _instalada(tmp_path, relogio)
    site.recusar = ("Acesso negado pelo proxy", {})        # 403 sem o código do site: a rede, não a licença
    assert lic.renovar() is None and lic.situacao().estado == Estado.ATIVA
    site.recusar = ("Licença bloqueada.", {"codigo": "bloqueada"})
    with pytest.raises(cliente.Recusado):
        lic.renovar()
    assert lic.situacao().modo == Modo.LEITURA and not (tmp_path / armazenamento.NOME).exists()


def test_licenca_aberta_em_outro_computador(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _instalada(tmp_path, relogio)
    site.aberta_em = "NOTE"
    with pytest.raises(cliente.Recusado):
        lic.renovar()
    assert lic.em_uso["computador"] == "NOTE" and lic.situacao().modo == Modo.LEITURA
    assert site.fechados == [MAQ]                         # parou aqui e avisou: só então o site passa a licença adiante
    site.fora_do_ar = True                                # desligar a internet não traz a licença de volta
    lic2, _ = _licenca(tmp_path, relogio, site)
    assert lic2.renovar() is None and lic2.situacao().modo == Modo.LEITURA
    site.fora_do_ar = False
    assert lic.renovar(assumir=True).estado == Estado.ATIVA and lic.em_uso == {}


def test_ao_sair_a_licenca_fica_livre_ou_reservada(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _instalada(tmp_path, relogio)
    lic.fechar()
    assert site.fechados == [MAQ]
    site.fora_do_ar = True                                # fechou e desligou a internet: não abre, pode estar em outro
    lic2, _ = _licenca(tmp_path, relogio, site)
    assert lic2.renovar() is None and lic2.situacao().modo == Modo.LEITURA
    site.fora_do_ar = False
    assert lic2.renovar().estado == Estado.ATIVA
    lic2.reservar = True                                  # vai para a obra: a licença fica presa a este computador
    lic2.fechar()
    assert site.fechados == [MAQ]
    site.fora_do_ar = True
    assert _licenca(tmp_path, relogio, site)[0].situacao().modo == Modo.COMPLETO


def test_sair_sem_internet_mantem_a_licenca_neste_computador(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _instalada(tmp_path, relogio)
    site.fora_do_ar = True                                # o site não soube: ela continua presa aqui, e aqui continua abrindo
    lic.fechar()
    assert _licenca(tmp_path, relogio, site)[0].situacao().modo == Modo.COMPLETO


def test_atrasar_o_relogio_nao_da_mais_tempo(tmp_path):
    relogio, aberto = [_t("2026-11-29T03:00:00Z")], [0.0]
    lic, site = _instalada(tmp_path, relogio)
    lic.decorrido = lambda: aberto[0]
    lic._marcar(relogio[0])
    aberto[0] = 1800                                      # meia hora de programa aberto com o relógio parado por alguém
    assert lic.registrar_abertura().restante == timedelta(hours=23, minutes=30)
    aberto[0] = 2 * 3600
    assert lic.registrar_abertura().modo == Modo.COMPLETO and lic.situacao().estado == Estado.INVALIDA
    lic2, _ = _licenca(tmp_path, relogio, site)           # reabrir com o relógio atrasado também não serve
    s = lic2.situacao()
    assert s.estado == Estado.INVALIDA and "voltou no tempo" in s.motivo


def test_testar_sem_licenca_no_cadastro(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio, com_licenca=False)
    lic.entrar("eng@exemplo.com", "certa")
    assert lic.licencas == [] and lic.teste == "disponivel"
    s = lic.testar()
    assert s.teste and s.restante == timedelta(days=15) and lic.renovar() is None
    site.fora_do_ar = True                                # o teste também funciona sem internet
    relogio[0] += timedelta(days=14)
    assert _licenca(tmp_path, relogio, site)[0].situacao().modo == Modo.COMPLETO


def test_na_copia_instalada_nenhuma_variavel_desliga_a_licenca(monkeypatch):
    monkeypatch.setenv("ESTRUCTO_LICENCA", "dispensar")
    assert not servico.exigida()
    monkeypatch.setattr(servico.sys, "frozen", True, raising=False)
    assert servico.exigida()


def test_resposta_adulterada_do_site_nao_e_gravada(tmp_path):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _instalada(tmp_path, relogio)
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
            assert pedido.full_url.endswith("/api/estructo/licenca/entrar") and timeout == cliente.TEMPO_LIMITE
            raise urllib.error.HTTPError(pedido.full_url, codigo, "x", {}, io.BytesIO(corpo))
        return abrir

    with pytest.raises(cliente.Recusado) as erro:
        cliente.entrar("e", "s", MAQ, abrir=abrir_com(409, b'{"erro": "limite", "codigo": "em_uso"}'))
    assert erro.value.status == 409 and str(erro.value) == "limite" and erro.value.codigo == "em_uso"
    with pytest.raises(cliente.SemConexao):
        cliente.entrar("e", "s", MAQ, abrir=abrir_com(503, b"{}"))

    def sem_rede(pedido, timeout):
        raise urllib.error.URLError("sem rede")
    with pytest.raises(cliente.SemConexao):
        cliente.renovar(MAQ, "t", "v", False, abrir=sem_rede)
    monkeypatch.setenv("ESTRUCTO_LICENCA_URL", "http://localhost:8000/")
    assert cliente.url_base() == "http://localhost:8000"


def test_modo_leitura_libera_abrir_ver_emitir_e_bloqueia_edicao():
    for livre in ("projeto.abrir", "projeto.salvar", "programa.licenca", "ver.vista3d", "etapa.7",
                  "documentacao.exportar", "documentacao.memorial", "bim.exportar_ifc"):
        assert modo.livre_em_leitura(livre), livre
    for preso in ("modelagem.pilar", "analise.processar", "editar.mover", "projeto.novo", "projeto.materiais",
                  "dimensionamento.vigas", "documentacao.gerar_detalhamento"):
        assert not modo.livre_em_leitura(preso), preso
