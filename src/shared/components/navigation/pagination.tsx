import { ChevronLeft, ChevronRight } from "lucide-react";

interface PaginationProps {
  total: number;
  page: number;
  pageSize: number;
  onChange: (page: number) => void;
}

export function Pagination({
  total,
  page,
  pageSize,
  onChange,
}: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const current = Math.min(page, pages);

  const start = Math.max(
    1,
    Math.min(current - 2, pages - 4),
  );

  const numbers = Array.from(
    { length: Math.min(5, pages) },
    (_, index) => start + index,
  );

  if (!total) return null;

  const button =
    "flex size-10 items-center justify-center rounded-xl text-sm font-medium transition-colors hover:bg-accent disabled:cursor-not-allowed disabled:opacity-35";

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-4">
      <p className="text-sm text-muted-foreground">
        {(current - 1) * pageSize + 1}–{Math.min(current * pageSize, total)}
        {" / "}
        {total} ta
      </p>

      {pages > 1 && (
        <nav
          aria-label="Sahifalash"
          className="flex items-center gap-1"
        >
          <button
            type="button"
            aria-label="Oldingi sahifa"
            disabled={current <= 1}
            onClick={() => onChange(current - 1)}
            className={button}
          >
            <ChevronLeft size={17} />
          </button>

          {numbers.map((number) => (
            <button
              type="button"
              key={number}
              aria-current={number === current ? "page" : undefined}
              onClick={() => onChange(number)}
              className={`${button} ${
                current === number
                  ? "bg-primary text-white hover:bg-primary"
                  : "text-muted-foreground"
              }`}
            >
              {number}
            </button>
          ))}

          <button
            type="button"
            aria-label="Keyingi sahifa"
            disabled={current >= pages}
            onClick={() => onChange(current + 1)}
            className={button}
          >
            <ChevronRight size={17} />
          </button>
        </nav>
      )}
    </div>
  );
}
