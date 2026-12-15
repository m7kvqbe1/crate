<script lang="ts">
  type Props = {
    label: string;
    checked: boolean;
    kind: "radio" | "check";
    onchange: () => void;
    name?: string;
    disabled?: boolean;
  };

  const { label, checked, kind, onchange, name, disabled = false }: Props = $props();
  const mark = $derived(kind === "radio" ? `(${checked ? "•" : " "})` : `[${checked ? "X" : " "}]`);
</script>

<label class="opt" class:on={checked} class:disabled>
  <input
    class="visually-hidden"
    type={kind === "radio" ? "radio" : "checkbox"}
    {name}
    {checked}
    {disabled}
    onchange={() => onchange()}
  />
  <span aria-hidden="true">{mark}</span>
  {label}
</label>

<style>
  .opt {
    display: block;
    white-space: pre;
    cursor: pointer;
    padding: 0 1ch;
    margin: 0 -1ch;
  }

  .opt:hover,
  .opt:focus-within {
    background: var(--cyan);
  }

  .opt.on {
    color: var(--white);
  }

  .opt.disabled {
    cursor: default;
    background: none;
    color: var(--dgrey);
  }
</style>
