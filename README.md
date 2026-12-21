# claude-skills (fork enxuto)

Fork de [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) (MIT) com só as 15 skills de engenharia e as 2 de design que eu uso.

## Instalar

```
/plugin marketplace add davidrappa/claude-skills
/plugin install engineering-advanced-skills@davidrappa-skills
/plugin install engineering-skills@davidrappa-skills
/plugin install product-skills@davidrappa-skills
```

## Atualizar uma skill a partir do upstream

Os caminhos de engenharia são os mesmos do upstream. Não faça merge do upstream inteiro: ele traz de volta tudo o que foi removido.

```
git fetch upstream
git checkout upstream/main -- engineering/skills/<nome>
git diff --cached   # leia os scripts que mudaram antes de commitar
```

As skills de design foram reescritas e enxutas. Atualize só os scripts, e o texto à mão:

| Skill aqui | Caminho no upstream |
|---|---|
| `product-team/skills/design-qa` | `product-team/skills/design-qa` |
| `product-team/skills/apple-hig-expert` | `product-team/apple-hig-expert/skills/apple-hig-expert` |
