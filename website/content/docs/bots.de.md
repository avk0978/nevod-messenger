# Bots und KI-Assistenten

Wo du Bots findest, wie du KI-Assistenten mit deinem eigenen Schlüssel nutzt, was das kostet und wer deine Unterhaltung mit einem Bot sieht.

## Was ein Bot in Nevod ist

Ein Bot ist ein Mitglied des Netzes wie ein Mensch, nur antwortet ein Programm. Es gibt einfache Bots — zum Beispiel wiederholt **Echo** auf Nevod Open deine Nachrichten, damit kannst du bequem prüfen, ob die Verbindung funktioniert — und **KI-Assistenten**, die mit Claude, ChatGPT oder Gemini antworten.

## Wo du Bots findest

- **Nodes** → tippe auf einen Node — seine Seite zeigt die Bots und Seiten, die der Node seinen Nutzern anbietet. Tippe auf einen Bot, um einen Chat mit ihm zu öffnen. Bist du noch nicht registriert, fragt die App nach einem Namen oder Spitznamen und registriert dich auf diesem Node.
- **Kontakte → Auf diesem Node** — die Bots deines Heim-Nodes.

Auf Nevod Open laufen derzeit **AI Assistant**, ein Assistent für alles, und **Tolmach**, ein Übersetzer.

Bots auf privaten Nodes richtet der Administrator des Nodes ein: Welche Bots du hast, hängt von deinem Node ab.

## KI-Assistenten mit deinem Schlüssel

KI-Assistenten in Nevod haben keinen eigenen bezahlten Zugang zu Claude, ChatGPT oder Gemini. Ein Bot antwortet mit **deinem eigenen Schlüssel** — so wählst du den Anbieter selbst und bezahlst ihn direkt, und weder der Node noch die Nevod-Entwickler sind an dieser Zahlung beteiligt.

**So verbindest du einen Schlüssel:**

1. Öffne einen Chat mit einem KI-Assistenten. Es erscheint „Dieser Bot antwortet mit deinem eigenen KI-Schlüssel.“ → **KI-Schlüssel hinzufügen**.
2. Arbeitet der Bot mit mehreren Anbietern, wähle den **Anbieter**: Claude (Anthropic), ChatGPT (OpenAI) oder Gemini (Google).
3. Hol dir einen Schlüssel auf der Website des Anbieters — der Link **Wo bekomme ich einen Schlüssel?** führt direkt zur richtigen Seite. Kopiere den Schlüssel und füge ihn in das Feld **API-Schlüssel einfügen** ein.
4. Lies, wohin deine Nachrichten gehen, schalte **Ich stimme zu** ein und tippe auf **Prüfen und speichern**. Die App prüft, ob der Schlüssel funktioniert.

Fertig — du kannst dem Bot schreiben. Anbieter oder Schlüssel wechseln — die Taste **Ändern** im Chat mit dem Bot. Ein Schlüssel pro Anbieter gilt für alle Bots: Ist schon ein Schlüssel gespeichert, bietet die App **Gespeicherten Schlüssel verwenden** an.

## Fotos, Sprachnachrichten und Videos

Einem KI-Assistenten kannst du nicht nur Text schicken. **⊕ → Foto oder Video** und das Mikrofon funktionieren im Chat mit einem Bot genauso wie mit einem Menschen.

| Was | Claude | ChatGPT | Gemini |
|---|---|---|---|
| Foto | ✓ | ✓ | ✓ |
| Sprachnachricht (bis 10 Minuten) | — | ✓ | ✓ |
| Video (bis 50 MB) | — | — | ✓ |

Auf eine Sprachnachricht antwortet der Bot so: zuerst „Erkannt: …“ — was er gehört hat —, darunter die Antwort. Versteht dein Anbieter eine solche Nachricht nicht, sagt der Bot, welchen Anbieter-Schlüssel er dafür braucht. Dokumente lassen sich über **Datei** nicht an einen Bot senden.

Das letzte Foto merkt sich der Bot 10 Minuten lang: Du kannst Folgefragen dazu stellen, ohne es erneut zu senden.

## Wie der Bot antwortet

- Der Bot antwortet in der Sprache der App, wenn du nicht um eine andere bittest. Der Übersetzer Tolmach übersetzt in die Sprache der App, und Text, der schon in ihr ist, ins Englische.
- Während der Bot eine Antwort vorbereitet, steht oben im Chat „schreibt…“.
- KI-Antworten können dauern, besonders auf Sprachnachrichten und Videos mit einem kostenlosen Schlüssel. Hat der Anbieter in der gewählten Zeit nicht geantwortet, meldet der Bot, dass der KI-Anbieter nicht antwortet.

## KI-Bot-Einstellungen

**Profil → Sicherheit → KI-Bot-Einstellungen**. Wartezeit und Token-Limit lassen sich auch im Schlüsselfenster im Chat mit dem Bot ändern (Taste **Ändern**).

- **Gespeicherte Schlüssel.** Schlüssel nach links wischen → **Schlüssel löschen**.
- **Auf die Antwort warten** — 1, 3, 5 oder 10 Minuten: wie lange der Bot auf die Antwort des Anbieters wartet.
- **Token-Limit für die Antwort** — von 1000 bis 16.000, standardmäßig 8000. Das Nachdenken des Modells und seine Antwort teilen sich dieses Limit. Passt eine Antwort nicht hinein, sagt der Bot das — erhöhe das Limit. Ein höheres Limit kann bei deinem Schlüssel mehr kosten.

Die Einstellungen gelten für alle Bots und werden sofort gespeichert.

## Was es kostet

Der Anbieter berechnet jede Anfrage — zu seinen eigenen Tarifen, vom Konto, mit dem dein Schlüssel verknüpft ist. Für Unterhaltungen mit einem Assistenten sind das meist kleine Beträge; manche Anbieter haben eine kostenlose Stufe mit Grenzen. Tarife und Grenzen findest du auf der Website des Anbieters; dort kannst du auch ein Ausgabenlimit für den Schlüssel festlegen — so gibst du nie mehr aus, als du beschlossen hast.

## Wer deine Unterhaltung mit einem KI-Bot sieht

Hier liegt der Unterschied zu normalen Unterhaltungen.

- **Dein Schlüssel** wird nur auf deinem Telefon gespeichert. Mit jeder Nachricht geht er verschlüsselt an den Bot; der Bot nutzt ihn für eine Anfrage beim Anbieter und speichert ihn nicht.
- **Deine Nachrichten an den Bot** entschlüsselt der Node, auf dem der Bot läuft, und gibt sie an den gewählten Anbieter weiter — sonst könnte die KI nicht antworten. **Der Anbieter (Anthropic, OpenAI oder Google) sieht deine Unterhaltung mit dem Bot** und verarbeitet sie nach seinen eigenen Regeln.
- **Fotos, Sprachnachrichten und Videos** hält der Bot nur bis zur Antwort in einer temporären Datei. Für Gemini wird ein Video für diese Zeit in den Speicher von Google hochgeladen und nach der Antwort gelöscht. Das letzte Foto behält der Bot bis zu 10 Minuten im Arbeitsspeicher und schreibt es nie auf die Festplatte.
- Zusammen mit dem Schlüssel teilt die App dem Bot die Sprache der App mit, damit er in ihr antwortet.
- Zwischen Menschen ändert sich nichts: Unterhaltungen zwischen Menschen sehen weder Nodes noch KI-Anbieter.

Schick KI-Bots deshalb nichts, was du dem Anbieter nicht zeigen willst: Passwörter, Kartennummern, persönliche Daten anderer. Mehr in der [Datenschutzerklärung](../../privacy/), Abschnitt 5.

> KI-Antworten können ungenau sein. Prüfe Wichtiges nach — besonders Übersetzungen von Dokumenten sowie medizinische, rechtliche und finanzielle Fragen.
