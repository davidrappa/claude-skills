# claude-skills (fork enxuto)

Fork de [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) (MIT) com só as 15 skills de engenharia que eu uso.

## Instalar

```
/plugin marketplace add davidrappa/claude-skills
/plugin install engineering-advanced-skills@davidrappa-skills
/plugin install engineering-skills@davidrappa-skills
```

## Atualizar uma skill a partir do upstream

Os caminhos são os mesmos do upstream. Não faça merge do upstream inteiro: ele traz de volta tudo o que foi removido.

```
git fetch upstream
git checkout upstream/main -- engineering/skills/<nome>
git diff --cached   # leia os scripts que mudaram antes de commitar
```
