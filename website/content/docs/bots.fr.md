# Bots et assistants IA

Où trouver des bots, comment utiliser les assistants IA avec votre propre clé, combien cela coûte et qui voit votre conversation avec un bot.

## Qu'est-ce qu'un bot dans Nevod

Un bot est un membre du réseau comme une personne, sauf que c'est un programme qui répond. Il y a des bots simples — par exemple **Echo** sur Nevod Open répète vos messages, pratique pour vérifier que la connexion fonctionne — et des **assistants IA** qui répondent avec Claude, ChatGPT ou Gemini.

## Où trouver des bots

- **Nœuds** → touchez un nœud : sa page montre les bots et les pages que le nœud propose à ses utilisateurs. Touchez un bot pour ouvrir une discussion avec lui. Si vous n'êtes pas encore inscrit, l'app demande un nom ou un pseudo et vous inscrit sur ce nœud.
- **Contacts → Sur ce nœud** : les bots de votre nœud d'attache.

Sur Nevod Open fonctionnent actuellement **AI Assistant**, un assistant polyvalent, et **Tolmach**, un traducteur.

Les bots des nœuds privés sont configurés par l'administrateur du nœud : les bots dont vous disposez dépendent de votre nœud.

## Les assistants IA avec votre propre clé

Les assistants IA de Nevod n'ont pas d'accès payant propre à Claude, ChatGPT ou Gemini. Un bot répond avec **votre propre clé** : vous choisissez ainsi le fournisseur et le payez directement, et ni le nœud ni les développeurs de Nevod ne participent à ce paiement.

**Comment connecter une clé :**

1. Ouvrez une discussion avec un assistant IA. « Ce bot répond avec votre propre clé d'IA. » s'affiche → **Ajouter une clé d'IA**.
2. Si le bot fonctionne avec plusieurs fournisseurs, choisissez le **Fournisseur** : Claude (Anthropic), ChatGPT (OpenAI) ou Gemini (Google).
3. Obtenez une clé sur le site du fournisseur : le lien **Où obtenir une clé ?** mène directement à la bonne page. Copiez la clé et collez-la dans le champ **Collez votre clé API**.
4. Lisez où vont vos messages, activez **J'accepte** et touchez **Vérifier et enregistrer**. L'app vérifie que la clé fonctionne.

C'est prêt : vous pouvez écrire au bot. Pour changer de fournisseur ou de clé, utilisez le bouton **Modifier** dans la discussion avec le bot. Une clé par fournisseur sert pour tous les bots : si une clé est déjà enregistrée, l'app propose **Utiliser la clé enregistrée**.

## Photos, messages vocaux et vidéos

Vous pouvez envoyer à un assistant IA autre chose que du texte. **⊕ → Photo ou vidéo** et le micro fonctionnent dans la discussion avec un bot comme avec une personne.

| Quoi | Claude | ChatGPT | Gemini |
|---|---|---|---|
| Photo | ✓ | ✓ | ✓ |
| Message vocal (jusqu'à 10 minutes) | — | ✓ | ✓ |
| Vidéo (jusqu'à 50 Mo) | — | — | ✓ |

À un message vocal, le bot répond ainsi : d'abord « Reconnu : … » — ce qu'il a entendu —, puis la réponse en dessous. Si votre fournisseur ne comprend pas ce type de message, le bot vous dit de quel fournisseur il faut la clé. Les documents ne peuvent pas être envoyés à un bot via **Fichier**.

Le bot se souvient de la dernière photo pendant 10 minutes : vous pouvez poser d'autres questions à son sujet sans la renvoyer.

## Comment le bot répond

- Le bot répond dans la langue de l'app, sauf si vous en demandez une autre. Le traducteur Tolmach traduit vers la langue de l'app, et un texte qui est déjà dans cette langue, vers l'anglais.
- Pendant que le bot prépare sa réponse, le haut de la discussion affiche « écrit… ».
- Les réponses de l'IA peuvent prendre du temps, surtout aux messages vocaux et aux vidéos avec une clé gratuite. Si le fournisseur n'a pas répondu dans le délai choisi, le bot indique que le fournisseur d'IA ne répond pas.

## Réglages des bots d'IA

**Profil → Sécurité → Réglages des bots d'IA**. Le délai d'attente et la limite de jetons peuvent aussi être modifiés dans la fenêtre de la clé, dans la discussion avec le bot (bouton **Modifier**).

- **Clés enregistrées.** Balayez une clé vers la gauche → **Supprimer la clé**.
- **Attendre la réponse** — 1, 3, 5 ou 10 minutes : combien de temps le bot attend la réponse du fournisseur.
- **Limite de jetons par réponse** — de 1000 à 16 000, 8000 par défaut. La réflexion du modèle et sa réponse partagent cette limite. Si une réponse n'y tient pas, le bot le dit : augmentez la limite. Une limite plus élevée peut coûter plus cher avec votre clé.

Les réglages sont communs à tous les bots et sont enregistrés aussitôt.

## Combien ça coûte

Le fournisseur facture chaque requête, à ses propres tarifs, sur le compte auquel votre clé est liée. Pour converser avec un assistant, ce sont en général de petites sommes ; certains fournisseurs ont une offre gratuite avec des limites. Consultez tarifs et limites sur le site du fournisseur ; vous pouvez aussi y fixer un plafond de dépenses pour la clé, pour ne jamais dépenser plus que prévu.

## Qui voit votre conversation avec un bot IA

C'est là que réside la différence avec une conversation ordinaire.

- **Votre clé** n'est conservée que sur votre téléphone. À chaque message, elle part chiffrée vers le bot ; le bot l'utilise pour une requête au fournisseur et ne la conserve pas.
- **Vos messages au bot** sont déchiffrés par le nœud sur lequel tourne le bot et transmis au fournisseur choisi, sans quoi l'IA ne pourrait pas répondre. **Le fournisseur (Anthropic, OpenAI ou Google) voit votre conversation avec le bot** et la traite selon ses propres règles.
- **Les photos, messages vocaux et vidéos** ne sont gardés par le bot dans un fichier temporaire que jusqu'à sa réponse. Pour Gemini, une vidéo est déposée pendant ce temps dans le stockage de Google et supprimée après la réponse. Le bot garde la dernière photo en mémoire jusqu'à 10 minutes et ne l'écrit jamais sur disque.
- Avec la clé, l'app indique au bot la langue de l'app, pour qu'il réponde dans cette langue.
- Entre personnes, rien ne change : les conversations entre personnes ne sont visibles ni par les nœuds ni par les fournisseurs d'IA.

N'envoyez donc pas aux bots IA ce que vous ne voulez pas montrer au fournisseur : mots de passe, numéros de carte, données personnelles d'autrui. Plus de détails dans la [Politique de confidentialité](../../privacy/), section 5.

> Les réponses de l'IA peuvent être inexactes. Vérifiez ce qui est important, en particulier les traductions de documents et les questions médicales, juridiques et financières.
