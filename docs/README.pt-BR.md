# glasses-search

[English](../README.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | **Português (Brasil)**

Leia o resumo publicado pelo próprio site em um **simulador de óculos inteligentes com 32 colunas e 8 linhas**. Digite a URL da página para ver o título, o resumo, a fonte e a data em que o responsável pela publicação conferiu a informação. O leitor funciona localmente, sem precisar de um modelo de IA.

Esta primeira versão experimental (MVP) funciona no terminal e em uma janela da área de trabalho. A interface [DeviceAdapter](../glasses/display.py) define como enviar o conteúdo de uma tela ao dispositivo. Ainda não houve integração nem testes com óculos físicos ou SDKs.

## Teste sem conexão

Execute os comandos a seguir na raiz do repositório. O cliente usa apenas a biblioteca padrão do Python e foi testado com o Python 3.13. Os exemplos de [três sites fictícios](../glasses/samples.py) funcionam sem acesso à internet.

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
python -B -m glasses --demo museum --size 24x6
```

O exemplo da biblioteca inclui a data de verificação. O exemplo da trilha não informa essa data, por isso a tela exibe `확인일 미상` (data de verificação desconhecida).

Para abrir o simulador na área de trabalho, use uma versão do Python com suporte ao Tk em um ambiente gráfico.

```sh
python -B -m glasses
```

A interface está em coreano. Cole a URL de uma página HTTPS pública e clique em **읽기** (Ler). **복사** (Copiar) copia a URL completa da página ou da fonte. No terminal, substitua `PAGE_URL` pelo endereço da página em `python -B -m glasses "PAGE_URL"`.

- Escolha `24x6`, `32x8` (padrão) ou `40x10`. Use as setas de **요약** (Resumo) ou Page Up/Down para ler o resumo até o fim. As setas de **출처** (Fonte) ou Alt + ←/→ alternam entre fontes sem mudar de página. **반투명 창** abre uma janela semitransparente. Pressione Esc para fechá-la.
- **최근 저장본** recupera da memória o último resumo obtido com sucesso pela internet. Ele é apagado ao fechar o aplicativo. O horário ao lado da cópia indica quando ela foi obtida. Se uma nova solicitação falhar, o leitor exibe o erro.
- No Windows, **화면 낭독** lê a tela atual em voz alta. **음성 명령** ativa o microfone para um único comando quando você clica no botão. As duas funções usam componentes locais do Windows. O reconhecimento requer um mecanismo instalado de coreano ou inglês dos EUA. Os comandos em inglês são `next`, `previous`, `next source`, `previous source` e `read`.

## Verificar páginas públicas

```sh
python -B -m glasses --check https://moatownmap.com/ https://moatownmap.com/qa.html
```

O [comando de verificação](../glasses/check.py) envia solicitações reais. Ele imprime uma linha JSON por URL, na ordem de entrada, com o status HTTP, os tempos em milissegundos e o resultado. Se alguma verificação falhar, o código de saída será 1. O exemplo do museu inclui uma [página HTML](../examples/museum/index.html) e um [resumo JSON](../examples/museum/guide.json) independentes. Antes de publicá-los, substitua `https://museum.example/` no JSON pela URL canônica da página.

## Como publicar um resumo em um site

“Resumo de contexto de IA” é um nome provisório. O [leitor v1](../glasses/brief.py) segue uma convenção experimental sem caráter de padrão oficial. Ele procura um único link explícito para o resumo no `<head>` do HTML inicial. Não executa JavaScript nem tenta adivinhar o caminho do arquivo.

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

Neste site fictício, `/notes/open.json` retorna uma resposta do tipo `application/json` com codificação UTF-8.

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "Biblioteca Luz da Lua",
  "summary": "De segunda a sexta, abrimos até as 21h. A caixa de devolução fica à direita da entrada principal.",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version` deve ser o número inteiro `1`. O valor de `page_url` deve corresponder à URL canônica declarada no HTML. Se a página não declarar uma URL canônica, o leitor usa a URL final da página. `type`, `title` e `summary` devem conter texto e não podem ficar vazios. Cada site pode definir seus próprios tipos. `source_url` e `checked_on` são opcionais.

## Como interpretar a tela

- Cada fonte aparece com a data de verificação do respectivo item (`YYYY-MM-DD`). Valores ausentes aparecem como desconhecidos. O leitor exibe um aviso se a data estiver no futuro, se a verificação tiver ocorrido há mais de 30 dias ou se a cobertura for parcial. O leitor não verifica a veracidade das informações por conta própria.
- `snapshot_date` é a data de referência do conjunto de dados. A data de verificação vem de `stage.checked_on` para a etapa de um projeto, de `verified_on` para cada notícia e de `checked_on` para cada tópico de perguntas e respostas.
- Mensagens distintas indicam ausência de resumo, versão incompatível, dados inválidos, divergência entre páginas, solicitação bloqueada ou falha de rede.

## Limites de rede e testes

O [cliente HTTP](../glasses/transport.py) acessa apenas endereços HTTPS públicos pela porta 443. Os links para os resumos e os redirecionamentos devem manter a mesma origem da página. As fontes citadas podem estar em outros sites e não são acessadas automaticamente. O tempo limite é de 8 segundos por solicitação, com até 3 redirecionamentos por recurso. O leitor aceita apenas respostas UTF-8 sem compressão, de até 512 KiB para HTML e 64 KiB para JSON.

```sh
python -B -m unittest discover -s tests -v
```

Os testes offline abrangem [descoberta e validação](../tests/test_brief.py), [cinco tipos de resumo do Moatown](../tests/test_moatown.py), [restrições de rede](../tests/test_transport.py) e [disposição dos elementos e controles da tela](../tests/test_display.py). Os testes do Tk são ignorados quando o Tk ou o ambiente gráfico não está disponível.
