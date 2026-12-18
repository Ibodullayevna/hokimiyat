import {
  Children,
  isValidElement,
  useRef,
  useState,
  type ReactNode,
} from "react";
import * as Select from "@radix-ui/react-select";
import { Check, ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "../../lib/utils";

interface OptionProps {
  value?: string | number;
  disabled?: boolean;
  children?: ReactNode;
}

interface OfficeSelectProps {
  id?: string;
  name?: string;
  value?: string | number;
  defaultValue?: string | number;
  disabled?: boolean;
  required?: boolean;
  className?: string;
  children: ReactNode;
  "aria-label"?: string;
  onChange?: (event: {
    target: { value: string };
    currentTarget: { value: string };
  }) => void;
}

const EMPTY_OPTION = "__office_empty_option__";

export function OfficeSelect({
  id,
  name,
  value,
  defaultValue,
  disabled,
  required,
  className,
  children,
  onChange,
  "aria-label": ariaLabel,
}: OfficeSelectProps) {
  const triggerRef = useRef<HTMLButtonElement>(null);

  const [open, setOpen] = useState(false);
  const [portalContainer, setPortalContainer] = useState<
    HTMLElement | undefined
  >();

  const options = Children.toArray(children)
    .filter(isValidElement<OptionProps>)
    .map((element) => ({
      value: String(element.props.value ?? element.props.children ?? ""),
      label: element.props.children,
      disabled: element.props.disabled,
    }));

  const emptyOption = options.find((option) => option.value === "");

  function encode(raw: string | number | undefined) {
    if (raw === undefined) return undefined;

    if (String(raw) === "" && !required && emptyOption) {
      return EMPTY_OPTION;
    }

    return String(raw);
  }

  return (
    <Select.Root
      name={name}
      value={encode(value)}
      defaultValue={encode(defaultValue)}
      disabled={disabled}
      required={required}
      open={open}
      onOpenChange={(next) => {
        if (next) {
          setPortalContainer(
            triggerRef.current?.closest("dialog") ?? undefined,
          );
        }

        setOpen(next);
      }}
      onValueChange={(next) => {
        const nextValue = next === EMPTY_OPTION ? "" : next;

        onChange?.({
          target: { value: nextValue },
          currentTarget: { value: nextValue },
        });
      }}
    >
      <Select.Trigger
        ref={triggerRef}
        id={id}
        aria-label={ariaLabel}
        className={cn(
          "inline-flex min-h-12 min-w-0 items-center justify-between gap-3",
          className,
          "rounded-[14px] border border-input bg-card px-4 text-left text-sm text-foreground",
          "transition-colors hover:border-primary/40",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25",
          "data-[state=open]:border-primary data-[placeholder]:text-muted-foreground",
          "disabled:cursor-not-allowed disabled:opacity-50",
          "[&>span]:min-w-0 [&>span]:truncate",
        )}
      >
        <Select.Value placeholder={emptyOption?.label ?? "Tanlang"} />

        <Select.Icon asChild>
          <ChevronDown
            size={18}
            strokeWidth={1.8}
            className={cn(
              "shrink-0 text-muted-foreground transition-transform duration-200",
              open && "rotate-180 text-primary",
            )}
          />
        </Select.Icon>
      </Select.Trigger>

      <Select.Portal container={portalContainer}>
        <Select.Content
          position="popper"
          side="bottom"
          align="start"
          sideOffset={7}
          collisionPadding={12}
          collisionBoundary={portalContainer}
          data-office-select-content
          className="z-[100] overflow-hidden rounded-[18px] border border-border bg-card shadow-[0_14px_45px_rgba(23,62,59,0.16)]"
          style={{
            minWidth: "var(--radix-select-trigger-width)",
            maxWidth: "calc(100vw - 24px)",
            maxHeight:
              "min(320px, var(--radix-select-content-available-height))",
          }}
        >
          <Select.ScrollUpButton className="flex h-7 items-center justify-center text-muted-foreground">
            <ChevronUp size={17} />
          </Select.ScrollUpButton>

          <Select.Viewport className="p-1.5">
            {options
              .filter((option) => !required || option.value !== "")
              .map((option) => (
                <Select.Item
                  key={option.value}
                  value={option.value === "" ? EMPTY_OPTION : option.value}
                  disabled={option.disabled}
                  textValue={
                    typeof option.label === "string" ? option.label : undefined
                  }
                  className="relative flex min-h-11 cursor-pointer select-none items-center rounded-xl py-2.5 pl-3.5 pr-10 text-sm text-foreground outline-none transition-colors data-[highlighted]:bg-accent data-[state=checked]:bg-gold-soft data-[state=checked]:font-medium data-[state=checked]:text-gold-foreground data-[disabled]:pointer-events-none data-[disabled]:opacity-40"
                >
                  <Select.ItemText>{option.label}</Select.ItemText>

                  <Select.ItemIndicator className="absolute right-3.5 flex items-center text-gold-foreground">
                    <Check size={17} strokeWidth={2.2} />
                  </Select.ItemIndicator>
                </Select.Item>
              ))}
          </Select.Viewport>

          <Select.ScrollDownButton className="flex h-7 items-center justify-center text-muted-foreground">
            <ChevronDown size={17} />
          </Select.ScrollDownButton>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  );
}
