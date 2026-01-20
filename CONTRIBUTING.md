# Contributing

## Development Setup

```bash
uv sync
ds dev  # lint, type-check, test
```

## Commands

- `ds setup` - install dependencies
- `ds serve` - run dev server
- `ds lint` - format and lint
- `ds types` - type check
- `ds test` - run tests
- `ds dev` - all of the above
- `ds publish` - deploy to server

## Code Style

- Use type hints (modern syntax: `Path | None` not `Optional[Path]`)
- Follow existing patterns
- Run `ds dev` before committing

## Commits

- Use prefixes: `add:`, `fix:`, `update:`, `remove:`, `refactor:`
- Keep titles lowercase
- Reference issues: `(#123)` or `(closes #123)`
