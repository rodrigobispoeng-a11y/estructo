## 15/12/2026 — GD.10b processos, típicos e assinaturas: «Gerar detalhamento» OBRA-3 dentro da meta

Meta do Eng. Rodrigo (cartão de 14/12/2026 13h10 UTC): «Gerar detalhamento» da OBRA-3 fora do render ≤ 20 s.

Depois do GD.10a (22,8 s), o que sobrava no caminho da tela:
- abrir os processos dos textos: no início por «spawn» (o do Windows e o do `emitir_obra`), o projeto ia em pickle uma
  vez por processo, na linha da tela (2,4 s depois do global). `vigas.processamento.iniciadores`: um pickle num
  arquivo temporário, lido por cada processo e apagado quando eles fecham (como o EM.15 na emissão); no «fork», o
  próprio projeto.
- a 1ª leitura da biblioteca de típicos da sessão (24 MB, 2,3 s): guardada em disco pelo conteúdo e pela impressão do
  código (`pilares.memoria_lances`, pasta `memoria-tipicos`); volta do pickle em 0,5 s.
- obra aberta de novo: as assinaturas do modelo (`processamento.assinaturas`) faziam o `asdict` do edifício inteiro,
  documentos e folhas incluídos, para tirá-los depois (1,3 s); agora só os campos que ficam (0,2 s, mesmo dicionário).
  As grelhas guardadas do último global lidas uma vez para os textos e os cabos.

Resultado (nuvem, 4 núcleos, sem render): depois do global na mesma sessão 22,8 → 16,5 s; obra aberta de novo
18,6–20,2 s. As 37 folhas, plantas de lajes, cabos, RPUs e vigas iguais (comparados sem os ids).
