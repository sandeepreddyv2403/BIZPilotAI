import React, { useCallback, useEffect, useState } from "react";
import "./InventoryPage.css";

import {
  fetchInventoryDashboard,
  fetchInventoryItems,
  fetchInventoryCategories,
  createInventoryCategory,
  fetchSuppliers,
  createSupplier,
  createInventoryItem,
  stockIn,
  adjustStock,
  fetchInventoryTransactions,
  fetchLowStockItems,
  fetchInventoryLowStockAlerts,
} from "../api/inventoryApi";
import StockRequestManagementPanel
    from "../components/StockRequestManagementPanel";
const emptyItem = {
  sku: "",
  part_name: "",
  description: "",
  brand: "",
  model_compatibility: "",
  unit: "piece",
  category_id: "",
  supplier_id: "",
  purchase_price: "0",
  selling_price: "0",
  quantity_on_hand: "0",
  minimum_stock_level: "0",
};

const emptyCategory = {
  name: "",
  description: "",
};

const emptySupplier = {
  supplier_name: "",
  contact_person: "",
  phone: "",
  email: "",
  address: "",
  tax_id: "",
  notes: "",
};

function getData(result) {
  return result?.data ?? result ?? {};
}

function money(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value || 0));
}

function quantity(value) {
  return Number(value || 0).toLocaleString("en-IN", {
    maximumFractionDigits: 2,
  });
}

export default function InventoryPage({ initialTab = null }) {
  const [activeTab, setActiveTab] = useState(initialTab || "items");

  useEffect(() => {
    if (initialTab) setActiveTab(initialTab);
  }, [initialTab]);

  const [dashboard, setDashboard] = useState({});
  const [items, setItems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [lowStockItems, setLowStockItems] = useState([]);
  const [inventoryAlerts, setInventoryAlerts] = useState([]);

  const [search, setSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [modal, setModal] = useState("");
  const [selectedItem, setSelectedItem] = useState(null);

  const [itemForm, setItemForm] = useState(emptyItem);
  const [categoryForm, setCategoryForm] = useState(emptyCategory);
  const [supplierForm, setSupplierForm] = useState(emptySupplier);

  const [stockForm, setStockForm] = useState({
    quantity: "",
    unit_cost: "",
    direction: "increase",
    notes: "",
  });

  const loadDashboard = useCallback(async () => {
    const result = await fetchInventoryDashboard();
    const data = getData(result);

    setDashboard(data.summary || {});
  }, []);

  const loadItems = useCallback(async () => {
    const result = await fetchInventoryItems({
      search,
      low_stock: lowStockOnly,
    });

    const data = getData(result);

    setItems(Array.isArray(data) ? data : data.items || []);
  }, [search, lowStockOnly]);

  const loadCategories = useCallback(async () => {
    const result = await fetchInventoryCategories();
    const data = getData(result);

    setCategories(Array.isArray(data) ? data : data.categories || []);
  }, []);

  const loadSuppliers = useCallback(async () => {
    const result = await fetchSuppliers();
    const data = getData(result);

    setSuppliers(Array.isArray(data) ? data : data.suppliers || []);
  }, []);

  const loadTransactions = useCallback(async () => {
    const result = await fetchInventoryTransactions({
      page: 1,
      per_page: 10,
    });

    const data = getData(result);

    setTransactions(Array.isArray(data) ? data : data.items || []);
  }, []);

  const loadLowStock = useCallback(async () => {
    const result = await fetchLowStockItems();
    const data = getData(result);

    setLowStockItems(Array.isArray(data) ? data : data.items || []);
  }, []);

  const loadInventoryAlerts = useCallback(async () => {
      const result = await fetchInventoryLowStockAlerts();
      const data = getData(result);

      setInventoryAlerts(
          Array.isArray(data.alerts) ? data.alerts : []
      );
  }, []);

  const loadAll = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      await Promise.all([
        loadDashboard(),
        loadItems(),
        loadCategories(),
        loadSuppliers(),
        loadTransactions(),
        loadLowStock(),
        loadInventoryAlerts,
      ]);
    } catch (err) {
      setError(err.message || "Unable to load inventory data.");
    } finally {
      setLoading(false);
    }
  }, [
    loadDashboard,
    loadItems,
    loadCategories,
    loadSuppliers,
    loadTransactions,
    loadLowStock,
    loadInventoryAlerts,
  ]);

  useEffect(() => {
    const initializeInventory = async () => {
      try {
        setLoading(true);
        setError("");

        await Promise.all([
          loadDashboard(),
          loadCategories(),
          loadSuppliers(),
          loadTransactions(),
          loadLowStock(),
          loadInventoryAlerts,
        ]);
      } catch (err) {
        setError(err.message || "Unable to load inventory data.");
      } finally {
        setLoading(false);
      }
    };

    initializeInventory();
  }, [
    loadDashboard,
    loadCategories,
    loadSuppliers,
    loadTransactions,
    loadLowStock,
    loadInventoryAlerts,
  ]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadItems().catch((err) => setError(err.message));
    }, 350);

    return () => clearTimeout(timer);
  }, [search, lowStockOnly, loadItems]);

  const refreshData = async () => {
    await Promise.all([
      loadDashboard(),
      loadItems(),
      loadTransactions(),
      loadLowStock(),
      loadInventoryAlerts,
    ]);
  };

  const openItemModal = () => {
    setItemForm(emptyItem);
    setError("");
    setModal("item");
  };

  const openStockModal = (item, mode) => {
    setSelectedItem(item);
    setStockForm({
      quantity: "",
      unit_cost: String(item.purchase_price || ""),
      direction: mode === "adjust" ? "increase" : "increase",
      notes: "",
    });
    setError("");
    setModal(mode);
  };

  const saveItem = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setError("");

      const payload = {
        ...itemForm,
        category_id: itemForm.category_id || null,
        supplier_id: itemForm.supplier_id || null,
        purchase_price: Number(itemForm.purchase_price),
        selling_price: Number(itemForm.selling_price),
        initial_quantity: Number(itemForm.quantity_on_hand),
        minimum_stock_level: Number(itemForm.minimum_stock_level),
      };

      await createInventoryItem(payload);

      setModal("");
      setNotice("Inventory item created successfully.");

      await refreshData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const saveCategory = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setError("");

      await createInventoryCategory(categoryForm);

      setCategoryForm(emptyCategory);
      setModal("");
      setNotice("Category created successfully.");

      await loadCategories();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const saveSupplier = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setError("");

      await createSupplier(supplierForm);

      setSupplierForm(emptySupplier);
      setModal("");
      setNotice("Supplier created successfully.");

      await loadSuppliers();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const saveStockOperation = async (event) => {
    event.preventDefault();

    if (!selectedItem) return;

    try {
      setSaving(true);
      setError("");

      const payload = {
        quantity: Number(stockForm.quantity),
        notes: stockForm.notes,
      };

      if (modal === "stockIn") {
        payload.unit_cost = Number(stockForm.unit_cost);
        await stockIn(selectedItem.id, payload);
        setNotice("Stock added successfully.");
      } else {
        payload.quantity_change = Number(stockForm.quantity);

        payload.direction = stockForm.direction === "increase" ? "in" : "out";

        delete payload.quantity;

        await adjustStock(selectedItem.id, payload);
        setNotice("Stock adjustment completed.");
      }

      setModal("");
      setSelectedItem(null);

      await refreshData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

const tabs = [
    { id: "items", label: "Parts & Items" },
    { id: "categories", label: "Categories" },
    { id: "suppliers", label: "Suppliers" },
    { id: "stockrequests", label: "Stock Requests" },
    { id: "alerts", label: "Stock Alerts" },
    { id: "transactions", label: "Transactions" },
    { id: "lowstock", label: "Low Stock" }
];

  const statCards = [
    {
      label: "Total Parts",
      value: quantity(dashboard.total_items),
      note: "Active inventory items",
      icon: "▦",
      color: "blue",
    },
    {
      label: "Total Stock Value",
      value: money(
        dashboard.inventory_value ?? dashboard.total_stock_value
      ),
      note: "Based on purchase price",
      icon: "₹",
      color: "green",
    },
    {
      label: "Low Stock Items",
      value: quantity(dashboard.low_stock_count),
      note: "Requiring replenishment",
      icon: "!",
      color: "orange",
    },
    {
      label: "Pending Requests",
      value: quantity(dashboard.pending_requests),
      note: "Awaiting review",
      icon: "◷",
      color: "purple",
    },
  ];

  return (
    <div className="inventory-page">
      <div className="inventory-header">
        <div>
          <div className="inventory-eyebrow">
            BUSINESS OPERATIONS / INVENTORY
          </div>

          <h1>Inventory Management</h1>

          <p>
            Manage spare parts, suppliers and stock movements across your
            business.
          </p>
        </div>

        <div className="inventory-header-actions">
          <button
            className="inventory-secondary-btn"
            onClick={loadAll}
            disabled={loading}
          >
            ↻ Refresh
          </button>

          <button className="inventory-primary-btn" onClick={openItemModal}>
            ＋ Add Part
          </button>
        </div>
      </div>

      {notice && (
        <div className="inventory-notice">
          {notice}
          <button onClick={() => setNotice("")}>×</button>
        </div>
      )}

      {error && (
        <div className="inventory-error">
          {error}
          <button onClick={() => setError("")}>×</button>
        </div>
      )}

      <div className="inventory-stats">
        {statCards.map((card) => (
          <div className="inventory-stat-card" key={card.label}>
            <div className={`inventory-stat-icon ${card.color}`}>
              {card.icon}
            </div>

            <div>
              <span>{card.label}</span>
              <h2>{loading ? "—" : card.value}</h2>
              <small>{card.note}</small>
            </div>
          </div>
        ))}
      </div>

      <div className="inventory-alert-banner">
        <div>
          <strong>Inventory health</strong>
          <p>{lowStockItems.length} item(s) currently need stock attention.</p>
        </div>

        <button onClick={() => setActiveTab("lowstock")}>
          View low stock →
        </button>
      </div>

      <section className="inventory-panel">
        <div className="inventory-panel-heading">
          <div>
            <h2>Inventory workspace</h2>
            <p>Manage your parts, stock and supplier records.</p>
          </div>
        </div>

        <div className="inventory-tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={activeTab === tab.id ? "active" : ""}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {activeTab === "items" && (
          <>
            <div className="inventory-toolbar">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search SKU, part name or brand..."
              />

              <label className="inventory-filter">
                <input
                  type="checkbox"
                  checked={lowStockOnly}
                  onChange={(e) => setLowStockOnly(e.target.checked)}
                />
                Low stock only
              </label>
            </div>

            <div className="inventory-table-wrap">
              <table className="inventory-table">
                <thead>
                  <tr>
                    <th>Part</th>
                    <th>SKU</th>
                    <th>Category</th>
                    <th>Available</th>
                    <th>Purchase Price</th>
                    <th>Stock Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {loading ? (
                    <tr>
                      <td colSpan="7" className="inventory-empty">
                        Loading inventory...
                      </td>
                    </tr>
                  ) : items.length === 0 ? (
                    <tr>
                      <td colSpan="7" className="inventory-empty">
                        No inventory items found.
                      </td>
                    </tr>
                  ) : (
                    items.map((item) => {
                      const stock = Number(item.quantity_on_hand || 0);
                      const minimum = Number(item.minimum_stock_level || 0);
                      const isOut = stock <= 0;
                      const isLow = !isOut && stock <= minimum;

                      return (
                        <tr key={item.id}>
                          <td>
                            <strong>{item.part_name}</strong>
                            <small className="inventory-subtext">
                              {item.brand || "No brand"}
                            </small>
                          </td>

                          <td>{item.sku || "—"}</td>

                          <td>
                            {item.category_name || item.category?.name || "—"}
                          </td>

                          <td>
                            <strong>{quantity(stock)}</strong>
                            <small className="inventory-subtext">
                              {item.unit || "piece"}
                            </small>
                          </td>

                          <td>{money(item.purchase_price)}</td>

                          <td>
                            <span
                              className={`inventory-status ${
                                isOut ? "out" : isLow ? "low" : "healthy"
                              }`}
                            >
                              {isOut
                                ? "Out of stock"
                                : isLow
                                  ? "Low stock"
                                  : "In stock"}
                            </span>
                          </td>

                          <td>
                            <div className="inventory-actions">
                              <button
                                onClick={() => openStockModal(item, "stockIn")}
                              >
                                Stock In
                              </button>

                              <button
                                onClick={() => openStockModal(item, "adjust")}
                              >
                                Adjust
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
{activeTab === "stockrequests" && (
    <StockRequestManagementPanel />
)}
        {activeTab === "categories" && (
          <>
            <div className="inventory-section-toolbar">
              <div>
                <h3>Part Categories</h3>
                <p>Organise your inventory by category.</p>
              </div>

              <button
                className="inventory-primary-btn"
                onClick={() => {
                  setCategoryForm(emptyCategory);
                  setModal("category");
                }}
              >
                ＋ Add Category
              </button>
            </div>

            <div className="inventory-simple-list">
              {categories.length === 0 ? (
                <div className="inventory-empty">
                  No categories created yet.
                </div>
              ) : (
                categories.map((category) => (
                  <div className="inventory-list-row" key={category.id}>
                    <div>
                      <strong>{category.name}</strong>
                      <small>{category.description || "No description"}</small>
                    </div>
                    <span className="inventory-status healthy">
                      {category.is_active === false ? "Inactive" : "Active"}
                    </span>
                  </div>
                ))
              )}
            </div>
          </>
        )}

        {activeTab === "suppliers" && (
          <>
            <div className="inventory-section-toolbar">
              <div>
                <h3>Supplier Directory</h3>
                <p>Manage your inventory suppliers.</p>
              </div>

              <button
                className="inventory-primary-btn"
                onClick={() => {
                  setSupplierForm(emptySupplier);
                  setModal("supplier");
                }}
              >
                ＋ Add Supplier
              </button>
            </div>

            <div className="inventory-simple-list">
              {suppliers.length === 0 ? (
                <div className="inventory-empty">No suppliers added yet.</div>
              ) : (
                suppliers.map((supplier) => (
                  <div className="inventory-list-row" key={supplier.id}>
                    <div>
                      <strong>{supplier.supplier_name}</strong>
                      <small>
                        {supplier.phone ||
                          supplier.email ||
                          "No contact details"}
                      </small>
                    </div>
                    <span className="inventory-status healthy">
                      {supplier.is_active === false ? "Inactive" : "Active"}
                    </span>
                  </div>
                ))
              )}
            </div>
          </>
        )}

        {activeTab === "transactions" && (
          <>
            <div className="inventory-section-toolbar">
              <div>
                <h3>Stock Transaction History</h3>
                <p>Recent stock movements in your business.</p>
              </div>
            </div>

            <div className="inventory-table-wrap">
              <table className="inventory-table">
                <thead>
                  <tr>
                    <th>Part</th>
                    <th>Transaction</th>
                    <th>Change</th>
                    <th>Before</th>
                    <th>After</th>
                    <th>Date</th>
                  </tr>
                </thead>

                <tbody>
                  {transactions.length === 0 ? (
                    <tr>
                      <td colSpan="6" className="inventory-empty">
                        No transactions found.
                      </td>
                    </tr>
                  ) : (
                    transactions.map((row) => (
                      <tr key={row.id}>
                        <td>
                          <strong>
                            {row.item_name ||
                              row.item?.part_name ||
                              "Inventory item"}
                          </strong>
                          <small className="inventory-subtext">
                            {row.sku || ""}
                          </small>
                        </td>

                        <td>
                          <span className="inventory-status healthy">
                            {row.transaction_type}
                          </span>
                        </td>

                        <td>{quantity(row.quantity_change)}</td>
                        <td>{quantity(row.quantity_before)}</td>
                        <td>{quantity(row.quantity_after)}</td>

                        <td>
                          {row.created_at
                            ? new Date(row.created_at).toLocaleString("en-IN")
                            : "—"}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
{activeTab === "alerts" && (
    <>
        <div className="inventory-section-toolbar">
            <div>
                <h3>Inventory Alerts</h3>
                <p>
                    Monitor parts that require replenishment.
                </p>
            </div>

            <button
                className="inventory-secondary-btn"
                onClick={loadInventoryAlerts}
            >
                ↻ Refresh Alerts
            </button>
        </div>

        <div className="inventory-alert-list">
            {inventoryAlerts.length === 0 ? (
                <div className="inventory-empty">
                    No stock alerts. Your inventory is healthy.
                </div>
            ) : (
                inventoryAlerts.map((alert) => (
                    <div
                        className="inventory-alert-item"
                        key={alert.inventory_item_id}
                    >
                        <div className="inventory-alert-item-main">
                            <span
                                className={
                                    alert.alert_type === "out_of_stock"
                                        ? "inventory-status danger"
                                        : "inventory-status warning"
                                }
                            >
                                {alert.alert_type === "out_of_stock"
                                    ? "Out of stock"
                                    : "Low stock"}
                            </span>

                            <strong>{alert.part_name}</strong>

                            <small>
                                SKU: {alert.sku || "—"}
                            </small>

                            <p>{alert.message}</p>
                        </div>

                        <div className="inventory-alert-quantities">
                            <div>
                                <small>Available</small>
                                <strong>
                                    {quantity(alert.current_quantity)}
                                    {" "}
                                    {alert.unit}
                                </strong>
                            </div>

                            <div>
                                <small>Minimum level</small>
                                <strong>
                                    {quantity(alert.minimum_stock_level)}
                                    {" "}
                                    {alert.unit}
                                </strong>
                            </div>
                        </div>

                        <button
                            className="inventory-text-btn"
                            onClick={() => setActiveTab("lowstock")}
                        >
                            Replenish stock
                        </button>
                    </div>
                ))
            )}
        </div>
    </>
)}
        {activeTab === "lowstock" && (
          <>
            <div className="inventory-section-toolbar">
              <div>
                <h3>Low Stock & Replenishment</h3>
                <p>Parts that have reached their minimum stock level.</p>
              </div>
            </div>

            <div className="inventory-table-wrap">
              <table className="inventory-table">
                <thead>
                  <tr>
                    <th>Part</th>
                    <th>SKU</th>
                    <th>Available</th>
                    <th>Minimum Level</th>
                    <th>Shortage</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {lowStockItems.length === 0 ? (
                    <tr>
                      <td colSpan="6" className="inventory-empty">
                        No low-stock items. Your inventory is healthy.
                      </td>
                    </tr>
                  ) : (
                    lowStockItems.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <strong>{item.part_name}</strong>
                        </td>
                        <td>{item.sku || "—"}</td>
                        <td>{quantity(item.quantity_on_hand)}</td>
                        <td>{quantity(item.minimum_stock_level)}</td>
                        <td>{quantity(item.shortage_quantity)}</td>
                        <td>
                          <button
                            className="inventory-text-btn"
                            onClick={() => openStockModal(item, "stockIn")}
                          >
                            Add Stock
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="inventory-recent-panel">
        <div>
          <h3>Inventory overview</h3>
          <p>Current stock summary from your inventory records.</p>
        </div>

        <div className="inventory-overview-row">
          <span>Total quantity across items</span>
          <strong>{quantity(dashboard.total_quantity)}</strong>
        </div>

        <div className="inventory-overview-row">
          <span>Out of stock items</span>
          <strong>{quantity(dashboard.out_of_stock_count)}</strong>
        </div>
      </section>

      {modal && (
        <div
          className="inventory-modal-overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !saving) {
              setModal("");
            }
          }}
        >
          <div className="inventory-modal">
            <div className="inventory-modal-heading">
              <div>
                <span className="inventory-eyebrow">INVENTORY MANAGEMENT</span>

                <h2>
                  {modal === "item" && "Add Inventory Part"}
                  {modal === "category" && "Add Category"}
                  {modal === "supplier" && "Add Supplier"}
                  {modal === "stockIn" && "Stock In"}
                  {modal === "adjust" && "Adjust Stock"}
                </h2>

                {selectedItem && <p>{selectedItem.part_name}</p>}
              </div>

              <button
                className="inventory-close-btn"
                disabled={saving}
                onClick={() => setModal("")}
              >
                ×
              </button>
            </div>

            {modal === "item" && (
              <form onSubmit={saveItem}>
                <div className="inventory-form-grid">
                  <label>
                    Part name *
                    <input
                      required
                      maxLength="150"
                      value={itemForm.part_name}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          part_name: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    SKU *
                    <input
                      required
                      maxLength="50"
                      value={itemForm.sku}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          sku: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Brand
                    <input
                      value={itemForm.brand}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          brand: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Unit
                    <select
                      value={itemForm.unit}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          unit: e.target.value,
                        })
                      }
                    >
                      <option value="piece">Piece</option>
                      <option value="set">Set</option>
                      <option value="box">Box</option>
                      <option value="meter">Meter</option>
                      <option value="liter">Liter</option>
                      <option value="kg">Kg</option>
                    </select>
                  </label>

                  <label>
                    Category
                    <select
                      value={itemForm.category_id}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          category_id: e.target.value,
                        })
                      }
                    >
                      <option value="">Select category</option>
                      {categories.map((category) => (
                        <option key={category.id} value={category.id}>
                          {category.name}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label>
                    Supplier
                    <select
                      value={itemForm.supplier_id}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          supplier_id: e.target.value,
                        })
                      }
                    >
                      <option value="">Select supplier</option>
                      {suppliers.map((supplier) => (
                        <option key={supplier.id} value={supplier.id}>
                          {supplier.supplier_name}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label>
                    Purchase price *
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={itemForm.purchase_price}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          purchase_price: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Selling price *
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={itemForm.selling_price}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          selling_price: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Opening quantity *
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={itemForm.quantity_on_hand}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          quantity_on_hand: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Minimum stock level *
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={itemForm.minimum_stock_level}
                      onChange={(e) =>
                        setItemForm({
                          ...itemForm,
                          minimum_stock_level: e.target.value,
                        })
                      }
                    />
                  </label>
                </div>

                <label>
                  Model compatibility
                  <input
                    value={itemForm.model_compatibility}
                    onChange={(e) =>
                      setItemForm({
                        ...itemForm,
                        model_compatibility: e.target.value,
                      })
                    }
                  />
                </label>

                <label>
                  Description
                  <textarea
                    rows="3"
                    value={itemForm.description}
                    onChange={(e) =>
                      setItemForm({
                        ...itemForm,
                        description: e.target.value,
                      })
                    }
                  />
                </label>

                <div className="inventory-modal-footer">
                  <button
                    type="button"
                    className="inventory-secondary-btn"
                    onClick={() => setModal("")}
                  >
                    Cancel
                  </button>

                  <button className="inventory-primary-btn" disabled={saving}>
                    {saving ? "Saving..." : "Create Part"}
                  </button>
                </div>
              </form>
            )}

            {modal === "category" && (
              <form onSubmit={saveCategory}>
                <label>
                  Category name *
                  <input
                    required
                    maxLength="100"
                    value={categoryForm.name}
                    onChange={(e) =>
                      setCategoryForm({
                        ...categoryForm,
                        name: e.target.value,
                      })
                    }
                  />
                </label>

                <label>
                  Description
                  <textarea
                    rows="3"
                    value={categoryForm.description}
                    onChange={(e) =>
                      setCategoryForm({
                        ...categoryForm,
                        description: e.target.value,
                      })
                    }
                  />
                </label>

                <div className="inventory-modal-footer">
                  <button
                    type="button"
                    className="inventory-secondary-btn"
                    onClick={() => setModal("")}
                  >
                    Cancel
                  </button>

                  <button className="inventory-primary-btn" disabled={saving}>
                    {saving ? "Saving..." : "Create Category"}
                  </button>
                </div>
              </form>
            )}

            {modal === "supplier" && (
              <form onSubmit={saveSupplier}>
                <label>
                  Supplier name *
                  <input
                    required
                    maxLength="150"
                    value={supplierForm.supplier_name}
                    onChange={(e) =>
                      setSupplierForm({
                        ...supplierForm,
                        supplier_name: e.target.value,
                      })
                    }
                  />
                </label>

                <div className="inventory-form-grid">
                  <label>
                    Contact person
                    <input
                      value={supplierForm.contact_person}
                      onChange={(e) =>
                        setSupplierForm({
                          ...supplierForm,
                          contact_person: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Phone
                    <input
                      value={supplierForm.phone}
                      onChange={(e) =>
                        setSupplierForm({
                          ...supplierForm,
                          phone: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Email
                    <input
                      type="email"
                      value={supplierForm.email}
                      onChange={(e) =>
                        setSupplierForm({
                          ...supplierForm,
                          email: e.target.value,
                        })
                      }
                    />
                  </label>

                  <label>
                    Tax ID
                    <input
                      value={supplierForm.tax_id}
                      onChange={(e) =>
                        setSupplierForm({
                          ...supplierForm,
                          tax_id: e.target.value,
                        })
                      }
                    />
                  </label>
                </div>

                <label>
                  Address
                  <textarea
                    rows="2"
                    value={supplierForm.address}
                    onChange={(e) =>
                      setSupplierForm({
                        ...supplierForm,
                        address: e.target.value,
                      })
                    }
                  />
                </label>

                <label>
                  Notes
                  <textarea
                    rows="2"
                    value={supplierForm.notes}
                    onChange={(e) =>
                      setSupplierForm({
                        ...supplierForm,
                        notes: e.target.value,
                      })
                    }
                  />
                </label>

                <div className="inventory-modal-footer">
                  <button
                    type="button"
                    className="inventory-secondary-btn"
                    onClick={() => setModal("")}
                  >
                    Cancel
                  </button>

                  <button className="inventory-primary-btn" disabled={saving}>
                    {saving ? "Saving..." : "Create Supplier"}
                  </button>
                </div>
              </form>
            )}

            {(modal === "stockIn" || modal === "adjust") && (
              <form onSubmit={saveStockOperation}>
                <label>
                  Quantity *
                  <input
                    required
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={stockForm.quantity}
                    onChange={(e) =>
                      setStockForm({
                        ...stockForm,
                        quantity: e.target.value,
                      })
                    }
                  />
                </label>

                {modal === "stockIn" && (
                  <label>
                    Purchase unit cost *
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={stockForm.unit_cost}
                      onChange={(e) =>
                        setStockForm({
                          ...stockForm,
                          unit_cost: e.target.value,
                        })
                      }
                    />
                  </label>
                )}

                {modal === "adjust" && (
                  <label>
                    Adjustment direction
                    <select
                      value={stockForm.direction}
                      onChange={(e) =>
                        setStockForm({
                          ...stockForm,
                          direction: e.target.value,
                        })
                      }
                    >
                      <option value="increase">Increase</option>
                      <option value="decrease">Decrease</option>
                    </select>
                  </label>
                )}

                <label>
                  Notes
                  <textarea
                    rows="3"
                    value={stockForm.notes}
                    onChange={(e) =>
                      setStockForm({
                        ...stockForm,
                        notes: e.target.value,
                      })
                    }
                    placeholder="Reason or reference..."
                  />
                </label>

                <div className="inventory-modal-footer">
                  <button
                    type="button"
                    className="inventory-secondary-btn"
                    onClick={() => setModal("")}
                  >
                    Cancel
                  </button>

                  <button className="inventory-primary-btn" disabled={saving}>
                    {saving ? "Processing..." : "Confirm"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
