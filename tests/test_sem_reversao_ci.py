"""PR que desfaz a main em silêncio (tools/ci/sem_reversao.py, 26/12/2026).

Oráculo: um repositório git sintético montado no próprio teste com a mesma história do caso real (pilha que junta a
main com `merge -s ours` e deixa de fora um PR já mesclado), e os merges normais que não podem acusar nada.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sem_reversao", RAIZ / "tools" / "ci" / "sem_reversao.py")
sem_reversao = importlib.util.module_from_spec(_spec)
sys.modules["sem_reversao"] = sem_reversao
_spec.loader.exec_module(sem_reversao)


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def _commit(repo, arquivos, msg):
    for nome, texto in arquivos.items():
        (repo / nome).write_text(texto, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


def _repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "config", "user.name", "t")
    _git(r, "config", "user.email", "t@t")
    _commit(r, {"a.py": "a = 1\n", "b.py": "b = 1\n", "c.py": "c = 1\n"}, "inicio")
    return r


def test_merge_ours_que_deixa_de_fora_um_pr_mesclado_acusa_o_arquivo(tmp_path):
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "pilha")
    _commit(r, {"a.py": "a = 2\n"}, "pilha mexe em a")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"b.py": "b = 2\n"}, "PR já mesclado mexe em b")        # o #2585 do caso real
    _commit(r, {"a.py": "a = 2\n"}, "squash do fundo da pilha")       # o #2563
    _git(r, "checkout", "-q", "pilha")
    _git(r, "merge", "-q", "-s", "ours", "main", "-m", "receita errada")
    assert sem_reversao.desfeitos("main", "HEAD", r) == ["b.py"]       # b = 1 na pilha, b = 2 na main


def test_merge_normal_da_main_nao_acusa_nada(tmp_path):
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "pr")
    _commit(r, {"a.py": "a = 3\n", "novo.py": "x = 1\n"}, "o PR")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"b.py": "b = 2\n"}, "outro PR")
    _git(r, "checkout", "-q", "pr")
    _git(r, "merge", "-q", "--no-edit", "main")
    assert sem_reversao.desfeitos("main", "HEAD", r) == []


def test_revert_feito_por_commit_do_proprio_pr_nao_acusa(tmp_path):
    """Desfazer de propósito (commit próprio, não merge) é mudança do PR e aparece no diff dele: não é silêncio."""
    r = _repo(tmp_path)
    _commit(r, {"c.py": "c = 2\n"}, "main mexe em c")
    _git(r, "checkout", "-q", "-b", "pr")
    _commit(r, {"c.py": "c = 1\n"}, "o PR volta c")
    assert sem_reversao.desfeitos("main", "HEAD", r) == []


def test_main_juntada_que_traz_ramo_de_outro_pr_conta_como_do_pr(tmp_path):
    """Os commits do ramo de baixo (ainda fora da main) são do PR: o que eles mudam não é a main desfeita."""
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "baixo")
    _commit(r, {"c.py": "c = 5\n"}, "baixo")
    _git(r, "checkout", "-q", "-b", "topo")
    _commit(r, {"a.py": "a = 5\n"}, "topo")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"b.py": "b = 9\n"}, "outro PR")
    _git(r, "checkout", "-q", "topo")
    _git(r, "merge", "-q", "--no-edit", "main")
    assert sem_reversao.desfeitos("main", "HEAD", r) == []


def test_saida_do_roteiro_com_e_sem_achado(tmp_path, monkeypatch, capsys):
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "pilha")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"b.py": "b = 2\n"}, "PR já mesclado")
    _git(r, "checkout", "-q", "pilha")
    monkeypatch.setattr(sem_reversao, "RAIZ", r)
    monkeypatch.setattr(sem_reversao.desfeitos, "__defaults__", ("origin/main", "HEAD", r))
    _git(r, "merge", "-q", "--no-edit", "main")
    assert sem_reversao.main(["--base", "main"]) == 0
    _git(r, "reset", "-q", "--hard", "HEAD~1")
    _git(r, "merge", "-q", "-s", "ours", "main", "-m", "receita errada")
    assert sem_reversao.main(["--base", "main"]) == 1
    assert "b.py" in capsys.readouterr().out


def test_conflito_resolvido_no_merge_com_conteudo_novo_nao_acusa(tmp_path):
    """Caso real do #2597 (aco/numeracao.py): o merge da main junta o lado da main com o do PR numa versão nova."""
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "pr")
    _commit(r, {"novo.py": "x = 1\n"}, "o PR")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"b.py": "b = 2\n"}, "outro PR")
    _git(r, "checkout", "-q", "pr")
    _git(r, "merge", "-q", "--no-commit", "main")
    (r / "b.py").write_text("b = 2\nb_escada = 3\n", encoding="utf-8")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "junta a main com o prefixo da escada")
    assert sem_reversao.desfeitos("main", "HEAD", r) == []


def test_arquivo_criado_na_main_e_apagado_pelo_merge_acusa(tmp_path):
    r = _repo(tmp_path)
    _git(r, "checkout", "-q", "-b", "pilha")
    _git(r, "checkout", "-q", "main")
    _commit(r, {"d.py": "d = 1\n"}, "PR já mesclado cria d")
    _git(r, "checkout", "-q", "pilha")
    _git(r, "merge", "-q", "-s", "ours", "main", "-m", "receita errada")
    assert sem_reversao.desfeitos("main", "HEAD", r) == ["d.py"]
