import { useMemo, useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router-dom';
import { DashboardSidebar } from '@/components/dashboard/DashboardSidebar';
import { DashboardHeader } from '@/components/dashboard/DashboardHeader';

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { Package, AlertTriangle, DollarSign, ArrowRight } from 'lucide-react';

import { cn } from '@/lib/utils';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useToast } from '@/hooks/use-toast';
import { AISummaryCard } from '@/components/ai/AISummaryCard';
import { apiFetch } from '@/lib/api';
import InventoryTable, { type ProductItem } from '@/components/inventory/InventoryTable';
import ChatBot from '@/components/inventory/ChatBot';
import { useCurrency } from '@/contexts/CurrencyContext';
import { useAuthContext } from '@/contexts/AuthContext';
import { CreatePODialog } from '@/components/inventory/CreatePODialog';
import { RawMaterialInventory } from '@/components/inventory/RawMaterialInventory';

type InventoryRecommendation = {
  product_id: string;
  product_name: string;
  currentStock: number;
  reorderPoint: number;
  reorderQty: number;
  safetyStock: number;
  targetStock: number;
  leadTime: number;
  costSavings: number;
  riskLevel: 'low' | 'medium' | 'high';
};

const Inventory = () => {
  const { t } = useTranslation();
  const { userRole } = useAuthContext();
  const isAllowedToApply = userRole === 'admin' || userRole === 'manager';
  const { formatCurrency } = useCurrency();
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);
  const [showCreatePO, setShowCreatePO] = useState(false);
  const [poSuggestedQty, setPoSuggestedQty] = useState<number | undefined>();
  const [searchParams, setSearchParams] = useSearchParams();
  const showRawMaterials = searchParams.get('view') === 'raw-materials';
  const planningParams = new URLSearchParams();
  for (const key of ['product', 'horizon', 'mode', 'units', 'daily', 'deadline']) {
    const value = searchParams.get(key);
    if (value) planningParams.set(key, value);
  }
  const rawInventoryParams = new URLSearchParams(planningParams);
  rawInventoryParams.set('view', 'raw-materials');
  const planLink = userRole && userRole !== 'viewer'
    ? { pathname: '/bom', search: planningParams.toString() }
    : undefined;
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const { mutateAsync: applyMutation, isPending: isApplying } = useMutation({
    mutationFn: async (item: InventoryRecommendation) => {
      const body = {
        product_id: item.product_id,
        quantity: item.reorderQty,
        reason: `restock_to_optimal (${item.currentStock} -> ${item.currentStock + item.reorderQty})`,
      };
      return apiFetch<{ success: boolean }>('/inventory/update', {
        method: 'POST',
        body: JSON.stringify(body),
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inventory-optimize'] });
      queryClient.invalidateQueries({ queryKey: ['products-list'] });
      toast({ title: t('inventory:toast.success'), description: t('inventory:toast.inventoryUpdated') });
    },
    onError: (error) => {
      toast({ title: t('inventory:toast.error'), description: (error as Error).message, variant: 'destructive' });
    },
  });

  const { data: productsData, isLoading: productsLoading } = useQuery({
    queryKey: ['products-list'],
    queryFn: () => apiFetch<{ items: ProductItem[]; total: number }>('/inventory/products'),
    enabled: !showRawMaterials,
  });

  const { data: inventoryRecommendations = [], isLoading: recommendationsLoading } = useQuery({
    queryKey: ['inventory-optimize', 13],
    queryFn: () => apiFetch<InventoryRecommendation[]>('/inventory/optimize?limit=13'),
    enabled: !showRawMaterials,
  });

  const products: ProductItem[] = useMemo(
    () => productsData?.items ?? [],
    [productsData?.items]
  );

  // Handle createPO query parameter from command center "Create PO" button
  useEffect(() => {
    const createPOFlag = searchParams.get('createPO');
    if (!showRawMaterials && createPOFlag === 'true' && !productsLoading && !recommendationsLoading && products.length > 0) {
      const alertId = searchParams.get('alertId');
      let matched = false;

      // Try to find the product related to this alert from recommendations
      if (alertId) {
        // Strip prefixes like "alert-stockout-" or "alert-low-" to get raw product_id
        const cleanProductId = alertId.replace(/^alert-(stockout|low)-/, '');
        const match = inventoryRecommendations.find(
          (r) => r.product_id === cleanProductId || r.product_id === alertId || r.product_name.toLowerCase().includes(cleanProductId.toLowerCase())
        );
        if (match) {
          const product = products.find((p) => p.product_id === match.product_id);
          if (product) {
            setSelectedProduct(product);
            setPoSuggestedQty(match.reorderQty || undefined);
            setShowCreatePO(true);
            matched = true;
          }
        }
      }

      // Fallback if no specific match was found or no alertId was provided
      if (!matched) {
        const highRisk = inventoryRecommendations.find((r) => r.riskLevel === 'high');
        const fallback = highRisk || inventoryRecommendations[0] || products[0];
        if (fallback) {
          const product = products.find((p) => p.product_id === fallback.product_id) || products[0];
          if (product) {
            setSelectedProduct(product);
            const optMatch = inventoryRecommendations.find((r) => r.product_id === product.product_id);
            setPoSuggestedQty(optMatch?.reorderQty || undefined);
            setShowCreatePO(true);
          }
        }
      }

      // Clean up query params
      searchParams.delete('createPO');
      searchParams.delete('alertId');
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams, products, inventoryRecommendations, productsLoading, recommendationsLoading, showRawMaterials]);

  const totalSavings = useMemo(
    () => inventoryRecommendations.reduce((sum, item) => sum + item.costSavings, 0),
    [inventoryRecommendations]
  );

  const comparisonData = useMemo(
    () => inventoryRecommendations.map((item) => ({
      name: item.product_name.split(' ').slice(0, 2).join(' '),
      current: item.currentStock,
      optimal: item.targetStock,
    })),
    [inventoryRecommendations]
  );

  return (
    <div className="flex min-h-screen bg-background">
      <DashboardSidebar />
      
      <div className="flex-1 flex flex-col min-w-0">
        <DashboardHeader 
          title={t('inventory:title')} 
          subtitle={t('inventory:subtitle')} 
        />

        <main className="flex-1 p-3 pb-24 sm:p-6 sm:pb-24 space-y-4 sm:space-y-6 overflow-y-auto">
          <nav aria-label={t('bom:inventoryViews')} className="flex flex-wrap gap-2">
            <Button asChild variant={showRawMaterials ? 'outline' : 'default'} size="sm">
              <Link to="/inventory" aria-current={showRawMaterials ? undefined : 'page'}>{t('bom:finishedProducts')}</Link>
            </Button>
            <Button asChild variant={showRawMaterials ? 'default' : 'outline'} size="sm">
              <Link to={{ pathname: '/inventory', search: rawInventoryParams.toString() }} aria-current={showRawMaterials ? 'page' : undefined}>
                {t('bom:rawMaterials')}
              </Link>
            </Button>
          </nav>
          {showRawMaterials ? (
            <RawMaterialInventory canEdit={isAllowedToApply} planLink={planLink} />
          ) : <>
          <AISummaryCard
            title={t('inventory:aiSummaryTitle')}
            sourceType="inventory"
            question={t('inventory:aiSummaryQuestion')}
          />

          {/* Summary Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-6">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
            >
              <Card className="border-success/30 bg-success/5">
                <CardContent className="pt-4 sm:pt-6">
                  <div className="flex items-center gap-3 sm:gap-4">
                    <div className="w-10 h-10 sm:w-12 sm:h-12 rounded-xl bg-success/10 flex items-center justify-center">
                      <DollarSign className="w-5 h-5 sm:w-6 sm:h-6 text-success" />
                    </div>
                    <div>
                      <p className="text-xs sm:text-sm text-muted-foreground">{t('inventory:kpi.estCostSavings')}</p>
                      <p className="text-xl sm:text-2xl font-bold text-success">
                        {formatCurrency(totalSavings)}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.1 }}
            >
              <Card>
                <CardContent className="pt-4 sm:pt-6">
                  <div className="flex items-center gap-3 sm:gap-4">
                    <div className="w-10 h-10 sm:w-12 sm:h-12 rounded-xl bg-primary/10 flex items-center justify-center">
                      <Package className="w-5 h-5 sm:w-6 sm:h-6 text-primary" />
                    </div>
                    <div>
                      <p className="text-xs sm:text-sm text-muted-foreground">{t('inventory:kpi.productsAnalyzed')}</p>
                      <p className="text-xl sm:text-2xl font-bold">{inventoryRecommendations.length}</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.2 }}
            >
              <Card>
                <CardContent className="pt-4 sm:pt-6">
                  <div className="flex items-center gap-3 sm:gap-4">
                    <div className="w-10 h-10 sm:w-12 sm:h-12 rounded-xl bg-warning/10 flex items-center justify-center">
                      <AlertTriangle className="w-5 h-5 sm:w-6 sm:h-6 text-warning" />
                    </div>
                    <div>
                      <p className="text-xs sm:text-sm text-muted-foreground">{t('inventory:kpi.highRiskItems')}</p>
                      <p className="text-xl sm:text-2xl font-bold">
                        {inventoryRecommendations.filter((i) => i.riskLevel === 'high').length}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          </div>

          {/* Products Table — Full Width */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.3 }}
            className="w-full"
          >
            <InventoryTable
              data={products}
              selectedId={selectedProduct?.product_id ?? null}
              onSelectItem={setSelectedProduct}
            />
          </motion.div>

          {/* AI Chat Assistant — Full Width below the table */}
          {userRole !== 'viewer' && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.35 }}
              className="h-[420px]"
            >
              <ChatBot focusedItem={selectedProduct} />
            </motion.div>
          )}

          {/* AI Recommendations */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.4 }}
          >
            <Card>
              <CardHeader className="pb-3 sm:pb-6">
                <CardTitle className="text-base sm:text-lg">{t('inventory:aiRecommendations.title')}</CardTitle>
                <CardDescription className="text-xs sm:text-sm">{t('inventory:aiRecommendations.description')}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 sm:space-y-4">
                {inventoryRecommendations.map((item, index) => (
                  <motion.div
                    key={item.product_id}
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.2, delay: Math.min(index * 0.05, 0.3) }}
                    className="p-3 sm:p-6 rounded-xl border border-border bg-card hover:border-primary/30 transition-colors"
                  >
                    <div className="flex flex-col gap-3 sm:gap-4">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2 sm:gap-3 flex-wrap">
                          <h4 className="text-sm sm:text-lg font-semibold">{item.product_name}</h4>
                          <Badge
                            variant={
                              item.riskLevel === 'high'
                                ? 'destructive'
                                : 'outline'
                            }
                            className={cn('text-xs', item.riskLevel === 'medium' && 'border-warning/50 text-warning')}
                          >
                            {t('inventory:riskLevel.' + item.riskLevel)}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-2">
                          {item.costSavings > 0 && (
                            <div className="text-right hidden sm:block">
                              <p className="text-xs text-muted-foreground">{t('inventory:aiRecommendations.savings')}</p>
                              <p className="text-sm sm:text-lg font-bold text-success">
                                +{formatCurrency(item.costSavings)}
                              </p>
                            </div>
                          )}
                          {isAllowedToApply && (
                            <Button size="sm" className="gap-1 h-8 text-xs sm:text-sm" onClick={() => applyMutation(item)} disabled={isApplying || item.reorderQty <= 0}>
                              {t(item.reorderQty > 0 ? 'inventory:aiRecommendations.apply' : 'inventory:aiRecommendations.enoughStock')}
                              {item.reorderQty > 0 && <ArrowRight className="w-3 h-3 sm:w-4 sm:h-4 rtl:rotate-180" />}
                            </Button>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-4 gap-2 sm:gap-4">
                        <div className="text-center">
                          <p className="text-[10px] sm:text-xs text-muted-foreground mb-0.5">{t('inventory:aiRecommendations.stock')}</p>
                          <p className={cn(
                            "text-sm sm:text-xl font-bold",
                            item.currentStock < item.reorderPoint ? 'text-destructive' : ''
                          )}>
                            {item.currentStock}
                          </p>
                        </div>
                        <div className="text-center">
                          <p className="text-[10px] sm:text-xs text-muted-foreground mb-0.5">{t('inventory:aiRecommendations.reorderPt')}</p>
                          <p className="text-sm sm:text-xl font-bold text-primary">{item.reorderPoint}</p>
                        </div>
                        <div className="text-center">
                          <p className="text-[10px] sm:text-xs text-muted-foreground mb-0.5">{t('inventory:aiRecommendations.reorderQty')}</p>
                          <p className="text-sm sm:text-xl font-bold text-accent">{item.reorderQty}</p>
                        </div>
                        <div className="text-center">
                          <p className="text-[10px] sm:text-xs text-muted-foreground mb-0.5">{t('inventory:aiRecommendations.safety')}</p>
                          <p className="text-sm sm:text-xl font-bold">{item.safetyStock}</p>
                        </div>
                      </div>

                      <div className="flex items-center justify-between sm:hidden text-xs text-muted-foreground">
                        <span>{t('inventory:aiRecommendations.leadTime', { days: item.leadTime })}</span>
                        {item.costSavings > 0 && (
                          <span className="font-bold text-success">+{formatCurrency(item.costSavings)}</span>
                        )}
                      </div>

                      <div className="pt-3 border-t border-border">
                        <div className="flex items-center justify-between text-xs sm:text-sm mb-1.5">
                          <span className="text-muted-foreground">{t('inventory:aiRecommendations.stockLevel')}</span>
                          <span className="font-medium">
                            {item.targetStock > 0
                              ? `${Math.round((item.currentStock / item.targetStock) * 100)}%`
                              : '—'}
                          </span>
                        </div>
                        <Progress 
                          value={item.targetStock > 0
                            ? Math.min(100, (item.currentStock / item.targetStock) * 100)
                            : 0}
                          className="h-1.5 sm:h-2"
                        />
                      </div>
                    </div>
                  </motion.div>
                ))}
              </CardContent>
            </Card>
          </motion.div>

          {/* Comparison Chart */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.5 }}
          >
            <Card>
              <CardHeader className="pb-3 sm:pb-6">
                <CardTitle className="text-base sm:text-lg">{t('inventory:comparisonChart.title')}</CardTitle>
                <CardDescription className="text-xs sm:text-sm">{t('inventory:comparisonChart.description')}</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-60 sm:h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={comparisonData} barGap={4}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                      <XAxis
                        dataKey="name"
                        tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }}
                        interval={0}
                        angle={-45}
                        textAnchor="end"
                        height={60}
                      />
                      <YAxis tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }} width={40} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'hsl(var(--card))',
                          border: '1px solid hsl(var(--border))',
                          borderRadius: '8px',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="current" name={t('inventory:comparisonChart.currentStock')} fill="hsl(var(--muted-foreground))" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="optimal" name={t('inventory:comparisonChart.optimalLevel')} fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          </motion.div>
          </>}
        </main>
      </div>

      <CreatePODialog
        open={showCreatePO}
        onOpenChange={setShowCreatePO}
        product={selectedProduct}
        suggestedQuantity={poSuggestedQty}
      />
    </div>
  );
};

export default Inventory;
