# Feishu Doc Archive

This file records the Feishu document used by Daily Paper Radar.

The visible Feishu URL may be a Wiki URL, for example:

https://my.feishu.cn/wiki/<wiki_node_token>

In that case:

- FEISHU_WIKI_TOKEN is the token after /wiki/
- FEISHU_DOC_TOKEN is NOT the wiki token
- FEISHU_DOC_TOKEN must be resolved from the Wiki node's obj_token
- The resolved obj_type must be docx

Required env file:

/home/ubuntu/projects/paper-radar/.feishu_doc.env

Required fields:

- FEISHU_APP_ID
- FEISHU_APP_SECRET
- FEISHU_WIKI_URL
- FEISHU_WIKI_TOKEN
- FEISHU_DOC_TOKEN
- FEISHU_DOC_URL

Resolve wiki token to docx token by running:

/home/ubuntu/projects/paper-radar/resolve_feishu_wiki_token.sh

The Feishu document must grant edit permission to the OpenClaw Feishu bot or to a group containing the bot.

The Feishu app must have document/wiki/drive permissions enabled and published in the Feishu Open Platform.
