---
title: "Um símbolo ausente de Logger no macOS 15 impediu meu app para Mac de abrir"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "Durante quatro dias o Yardlet fechou ao abrir no macOS 15. O SDK marca Logger.isEnabled(type:) como disponível desde o macOS 11, mas a libswiftos do macOS 15.6.1 não tem esse símbolo."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que roda agentes de programação como Codex e Claude Code em uma única janela. Os requisitos pedem macOS 15 ou posterior. Durante quatro dias, ele fechou na hora em que abria no macOS 15, e eu nem desconfiava.

## Como descobri

Em 31 de outubro, eu estava preparando o MacBook da empresa para um teste comparativo de desempenho. Esse Mac ainda roda macOS 15.6.1. O Yardlet fechou assim que abriu: nenhuma janela, só um relatório de crash. Na hora, achei que o Mac da empresa fosse antigo demais.

```text Crash report
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

Esse símbolo é `Logger.isEnabled(type:)`, do módulo `os`. Usei esse método em um único lugar, para evitar montar mensagens de debug sobre seleção de texto quando ninguém está lendo esses logs.

Baixei as imagens de disco públicas das versões 0.11.0, 0.11.4 e 0.11.5 e conferi com `nm -u`. Todas as três importam o símbolo. A 0.11.0, primeira release pública, saiu em 27 de outubro. Meu Mac roda macOS 27, então eu nunca tinha topado com o problema.

## Por que compilou

O deployment target é macOS 15, então eu esperava um erro de disponibilidade ao chamar qualquer API mais recente. No SDK do Xcode 27.1, `Logger` aparece como disponível desde o macOS 11, e `isEnabled(type:)` não tem anotação própria de disponibilidade (trecho resumido):

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

Por isso o compilador assume que o método existe desde o macOS 11. Só que o SDK do macOS 15.5 que vem nas Command Line Tools não tem esse símbolo em `libswiftos.tbd`, o SDK 27 tem, e a `libswiftos.dylib` do macOS 15.6.1 não o exporta. Não cheguei a testar no macOS 26.

> **Atualização, 5 de novembro:** Quinn, do Apple Developer Technical Support, verificou o macOS 26 depois da publicação. O símbolo não existe na 26.2 e já aparece na 26.7.1; pelos registros de bugs da Apple, ele entrou na 26.4. Ele também abriu um bug para a divergência de disponibilidade. [Veja a resposta dele no Apple Developer Forums](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## A correção

`OSLog` tem seu próprio `isEnabled(type:)`, que chama a função C `os_log_type_enabled`, disponível desde o macOS 10.12. Passei a guardar um handle de `OSLog`, criar o `Logger` a partir dele e checar pelo handle:

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## Verificando as outras importações

Não queria descobrir o próximo símbolo faltando do mesmo jeito. No Mac com macOS 15.6.1, listei os símbolos que o binário importa sem weak linking e comparei cada um com o que a biblioteca do sistema exporta ali. Aqui está uma versão simplificada do script (sem checar códigos de saída):

```python check-imports.py
import re, subprocess, sys

def run(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout

def short(path):
    name = re.sub(r"\.dylib$", "", path.split("/")[-1])
    return re.sub(r"(\.[A-Z0-9]+)+$", "", name)

binary = sys.argv[1]
wanted = {}
for line in run("dyld_info", "-imports", binary).splitlines():
    m = re.match(r"\s+0x[0-9A-F]+\s+(_\S+)\s+(\[weak-import\]\s+)?\(from (\S+)\)", line)
    if m and not m.group(2):
        wanted.setdefault(m.group(3), set()).add(m.group(1))

for line in run("dyld_info", "-dependents", binary).splitlines():
    path = line.strip().split()[-1] if line.strip() else ""
    if not path.startswith(("/usr/lib", "/System")) or short(path) not in wanted:
        continue
    libraries = [path] + [l.split()[-1] for l in run("dyld_info", "-dependents", path).splitlines() if "re-export" in l]
    exported = set()
    for library in libraries:
        exported |= set(re.findall(r"(_\S+)", run("dyld_info", "-exports", library)))
    for symbol in sorted(wanted[short(path)] - exported):
        print(short(path), run("xcrun", "swift-demangle", "--compact", symbol).strip())
```

O script segue reexportações diretas, já que o SwiftUI reexporta o SwiftUICore no macOS 15. Na versão 0.11.5, entre 4,261 importações fortes, ele imprimiu uma única linha: `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`.

A versão 0.11.6 saiu na mesma noite. Antes de publicar, copiei a imagem de disco notarizada para o Mac com macOS 15.6.1. O script não imprimiu nada para as 4,291 importações, e o app abriu e ficou de pé quando rodei com um diretório home vazio.

## O que mudou

Agora cada release passa por essa checagem e por um teste abrindo o app de verdade nesse Mac com macOS 15 antes de sair. Ainda quero montar um job de CI que abra o app na versão mais antiga suportada do macOS, mas não cheguei lá.

Eu tratava o deployment target como uma garantia do compilador. Na prática, ele só garante o que o SDK declara, e neste caso o SDK declarava macOS 11.
