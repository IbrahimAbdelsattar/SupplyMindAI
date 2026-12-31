import React, { useMemo, useState, useCallback, useRef, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { ArrowUpDown, Package, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { List, type RowComponentProps } from "react-window";
import { useCurrency } from "@/contexts/CurrencyContext";

export interface ProductItem {
  product_id: string;
  product_name: string;
  category: string;
  type: string;
  size: string;
  min_price: number;
  max_price: number;
}

interface InventoryTableProps {
  data: ProductItem[];
  selectedId: string | null;
  onSelectItem: (item: ProductItem) => void;
}

type SortField = "product_id" | "product_name" | "category" | "type" | "size" | "min_price" | "max_price";

const ROW_HEIGHT = 52;
const LIST_MAX_HEIGHT = 572;

interface RowData {
  items: ProductItem[];
  selectedId: string | null;
  onSelectItem: (item: ProductItem) => void;
  formatCurrency: (amount: number) => string;
}

/** Shared by the header and the rows so their columns line up. */
const GRID =
  "grid items-center grid-cols-[minmax(90px,1fr)_minmax(160px,2fr)_minmax(100px,1fr)_minmax(90px,1fr)_minmax(80px,1fr)_minmax(110px,1fr)_minmax(110px,1fr)]";

function Row({ index, style, items, selectedId, onSelectItem, formatCurrency }: RowComponentProps<RowData>) {
  const item = items[index];

  if (!item) return null;

  return (
    <div
      style={style}
      className={cn(
        GRID,
        "cursor-pointer transition-colors border-b border-border/50 text-sm focus-visible:outline-none focus-visible:bg-muted",
        selectedId === item.product_id ? "bg-accent/20" : "hover:bg-muted/50"
      )}
      role="button"
      tabIndex={0}
      aria-pressed={selectedId === item.product_id}
      onClick={() => onSelectItem(item)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelectItem(item);
        }
      }}
    >
      <div className="px-4 py-3 font-mono text-xs truncate">{item.product_id}</div>
      <div className="px-4 py-3 font-medium truncate">{item.product_name}</div>
      <div className="px-4 py-3 truncate">{item.category}</div>
      <div className="px-4 py-3 truncate">{item.type}</div>
      <div className="px-4 py-3 truncate">{item.size}</div>
      <div className="px-4 py-3 text-end font-mono text-xs">{formatCurrency(item.min_price ?? 0)}</div>
      <div className="px-4 py-3 text-end font-mono text-xs">{formatCurrency(item.max_price ?? 0)}</div>
    </div>
  );
}

export default function InventoryTable({ data, selectedId, onSelectItem }: InventoryTableProps) {
  const { t } = useTranslation();
  const { formatCurrency } = useCurrency();
  const [search, setSearch] = useState("");
  const [sortField, setSortField] = useState<SortField>("product_id");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const searchTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const debouncedSearch = useCallback((value: string) => {
    if (searchTimeoutRef.current) clearTimeout(searchTimeoutRef.current);
    searchTimeoutRef.current = setTimeout(() => setSearch(value), 150);
  }, []);

  useEffect(() => () => {
    if (searchTimeoutRef.current) clearTimeout(searchTimeoutRef.current);
  }, []);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return data
      .filter((item) => {
        if (!q) return true;
        return (
          item.product_id.toLowerCase().includes(q) ||
          item.product_name.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q) ||
          item.type.toLowerCase().includes(q) ||
          item.size.toLowerCase().includes(q)
        );
      })
      .sort((a, b) => {
        const av = a[sortField];
        const bv = b[sortField];
        const cmp = typeof av === "number" && typeof bv === "number"
          ? av - bv
          : String(av).localeCompare(String(bv));
        return sortDir === "asc" ? cmp : -cmp;
      });
  }, [data, search, sortField, sortDir]);

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDir((dir) => (dir === "asc" ? "desc" : "asc"));
    } else {
      setSortField(field);
      setSortDir("asc");
    }
  };

  const itemData: RowData = useMemo(
    () => ({ items: filtered, selectedId, onSelectItem, formatCurrency }),
    [filtered, selectedId, onSelectItem, formatCurrency]
  );

  const SortHeader = ({ field, children, className }: { field: SortField; children: React.ReactNode; className?: string }) => (
    <button
      type="button"
      className={cn("w-full px-4 py-3 select-none flex items-center gap-1 whitespace-nowrap hover:text-primary transition-colors", className)}
      onClick={() => toggleSort(field)}
    >
      {children}
      <ArrowUpDown className="h-3 w-3 text-muted-foreground shrink-0" />
    </button>
  );

  const listHeight = Math.min(filtered.length * ROW_HEIGHT, LIST_MAX_HEIGHT);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Package className="h-6 w-6 text-primary" />
        <h1 className="text-xl font-bold text-foreground">{t("inventory:table.products")}</h1>
        <span className="text-sm text-muted-foreground">{t("inventory:table.itemCount", { count: filtered.length })}</span>
        <div className="relative ms-auto w-full sm:w-64">
          <Search className="absolute left-3 rtl:left-auto rtl:right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder={t('inventory:table.searchPlaceholder')}
            onChange={(e) => debouncedSearch(e.target.value)}
            className="pl-9 rtl:pl-3 rtl:pr-9"
          />
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border bg-card">
        <div style={{ minWidth: "760px" }}>
        <div style={{ height: listHeight + 48 }}>
        <div className={cn(GRID, "border-b border-border bg-muted/50 font-medium text-sm h-12")}>
          <div>
            <SortHeader field="product_id">{t("inventory:table.sku")}</SortHeader>
          </div>
          <div>
            <SortHeader field="product_name">{t("inventory:table.name")}</SortHeader>
          </div>
          <div>
            <SortHeader field="category">{t("inventory:table.category")}</SortHeader>
          </div>
          <div>
            <SortHeader field="type">{t("inventory:table.type")}</SortHeader>
          </div>
          <div>
            <SortHeader field="size">{t("inventory:table.size")}</SortHeader>
          </div>
          <div>
            <SortHeader field="min_price" className="justify-end">{t("inventory:table.minPrice")}</SortHeader>
          </div>
          <div>
            <SortHeader field="max_price" className="justify-end">{t("inventory:table.maxPrice")}</SortHeader>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="py-10 text-center text-muted-foreground">{t('inventory:table.noResults')}</div>
        ) : (
          <List
            style={{ height: listHeight, width: "100%" }}
            rowCount={filtered.length}
            rowHeight={ROW_HEIGHT}
            rowProps={itemData}
            overscanCount={5}
            rowComponent={Row}
          />
        )}
      </div>
        </div>
      </div>
    </div>
  );
}
