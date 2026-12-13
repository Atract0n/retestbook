<img src="docs/assets/retestbook.svg" width="100%" alt="Retestbook — Caderno de pentest para o terminal">

[English](README.md) · [Relatório de exemplo](docs/exemplo.md) · [Guia de uso em inglês](docs/guide.md) · [Versões](https://github.com/Atract0n/retestbook/releases) · [MIT](LICENSE)

**Quais correções resistiram ao reteste?** Salve o estado do projeto ao fim de uma avaliação, registre a rodada seguinte e confira o que mudou. O Retestbook reúne achados, impressões digitais de evidências e o histórico de cada reteste em um banco SQLite local.

Use em avaliações autorizadas. O programa funciona offline com Python 3.10 ou superior e a biblioteca padrão. Você informa os achados e os resultados dos retestes.

<img src="docs/assets/desk.svg" width="100%" alt="Comparação de seis achados fictícios. Dois novos, dois corrigidos, um reaberto e um pendente. O painel à direita mostra o histórico do item selecionado.">

## Experimente uma rodada

**Versão portátil** · Baixe o [ZIP da versão](https://github.com/Atract0n/retestbook/releases), extraia o arquivo e execute `python retestbook.pyz demo` na pasta extraída. Você também pode executar o projeto direto do código-fonte.

```sh
git clone https://github.com/Atract0n/retestbook.git
cd retestbook
python -m retestbook demo
```

Se necessário, use `python3`. A demonstração roda em memória. Ao sair, só ficam os relatórios que você decidir exportar.

1. Pressione **Tab** para comparar os seis achados fictícios com a rodada `round-1`.
2. Pressione **/**, digite `identity` e confirme com **Enter**. Pressione **Enter** novamente para entender por que o item RB-001 foi reaberto.
3. Volte com **Esc** e pressione **t**. Digite `pass` e registre uma observação privada. Confira a atualização dos totais.
4. Pressione **:**, digite `report` e confirme com **Enter**. Escolha um novo arquivo, como `revisao.html`, e digite `pt` para gerar o relatório em português.

Para ver o resumo sem abrir o painel, execute `python -m retestbook demo --plain`. A interface do terminal está em inglês. Os títulos, rótulos e estados dos relatórios HTML e Markdown podem sair em português ou inglês. O programa preserva o texto que você escreveu.

## Crie seu caderno

```sh
python -m retestbook init "Estúdio" --scope "Revisão autorizada do portal de suporte"
python -m retestbook --lang pt
```

Use **a** para registrar um achado, **m** para dar um nome ao ponto de comparação e **t** para registrar um reteste. O resultado `pass` marca o achado como corrigido. Se um reteste posterior falhar, `fail` reabre o achado e preserva as duas observações no histórico.

| Teclas | Ação |
| --- | --- |
| `:` ou `Ctrl+K` · `?` | Pesquisar comandos pelo nome ou consultar os atalhos |
| `↑` `↓` ou `k` `j` · `g` `G` | Navegar pelos achados ou pular para o primeiro ou o último |
| `Enter` · `Esc` | Abrir o histórico ou voltar |
| `/` · `r` `s` `d` · `c` | Buscar enquanto digita, filtrar por risco, estado ou mudança e limpar os filtros |
| `o` | Ordenar por risco, ID, área ou responsável |
| `1` `2` ou `Tab` · `b` | Alternar a tela ou escolher uma rodada de referência |
| `a` `n` `t` · `m` | Registrar achado, nota privada, reteste ou ponto de comparação |
| `e` `v` | Registrar a impressão digital de um arquivo ou conferir a mais recente |
| `x` | Exportar o projeto inteiro em HTML, Markdown ou JSON |
| `p` `P` · `R` · `q` | Alternar ou criar projetos, atualizar ou sair |

O painel requer um terminal UTF-8 com pelo menos 52 colunas e 15 linhas. A partir de 109 colunas e 18 linhas, ele mostra o histórico ao lado da lista. Defina `NO_COLOR=1` para desligar as cores.

## Use pela linha de comando

```sh
python -m retestbook add "Revisão sem data" --asset Suporte --risk medium --owner Lee
python -m retestbook mark primeira
python -m retestbook retest 1 pass --note "A data aparece na amostra"
python -m retestbook diff primeira --change fixed --json
python -m retestbook --lang pt export revisao.html --since primeira
```

Para conferir uma evidência que já está no seu computador, use `python -m retestbook attach 1 arquivo.txt` e depois `python -m retestbook verify 1 arquivo.txt`. A saída `MATCH` indica que o tamanho e o SHA-256 coincidem com o registro anterior.

## Antes de compartilhar

- O banco local em `.retestbook/book.sqlite3` fica **sem criptografia**. Proteja o arquivo e mantenha-o fora do controle de versão. Notas privadas aparecem no painel e no comando `show`. Argumentos da linha de comando podem ficar no histórico do shell.
- O Retestbook guarda o SHA-256 e o tamanho em bytes. Mantenha os originais em separado. A conferência depende da integridade do banco e não comprova a origem do arquivo.
- Os relatórios omitem notas privadas, conteúdo dos arquivos e hashes. A exportação inclui **todo o projeto**, mesmo com filtros ativos. Revise escopo, títulos, áreas, responsáveis, impacto e correções antes de enviar.

[Como contribuir](CONTRIBUTING.md) · [Licença MIT](LICENSE) · [ATRACTØN](https://github.com/Atract0n)
