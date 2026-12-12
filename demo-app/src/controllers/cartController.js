const PRODUCTS = {
  tshirt: {
    id: "tshirt",
    name: "T-shirt",
    price: 500,
  },
};

const COUPONS = {
  SAVE1000: 1000,
};

let cart = {
  items: [],
  coupons: [],
};

function calculateTotals() {
  const subtotal = cart.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  );
  const discountAmount = cart.coupons.reduce(
    (sum, code) => sum + (COUPONS[code] || 0),
    0
  );
  const finalTotal = subtotal - discountAmount;

  return {
    subtotal,
    discountAmount,
    finalTotal,
  };
}

function getCartSnapshot() {
  return {
    items: cart.items,
    coupons: cart.coupons,
    ...calculateTotals(),
  };
}

exports.getCart = (_req, res) => {
  res.json(getCartSnapshot());
};

exports.addToCart = (req, res) => {
  const productId = (req.body && req.body.productId) || "tshirt";
  const quantity = Number((req.body && req.body.quantity) || 1);
  const product = PRODUCTS[productId];

  if (!product) {
    return res.status(404).json({ error: "Product not found" });
  }
  if (!Number.isInteger(quantity) || quantity <= 0) {
    return res.status(400).json({ error: "Quantity must be a positive integer" });
  }

  const existing = cart.items.find((item) => item.id === product.id);
  if (existing) {
    existing.quantity += quantity;
  } else {
    cart.items.push({ ...product, quantity });
  }

  return res.json(getCartSnapshot());
};

exports.applyCoupon = (req, res) => {
  const rawCode = (req.body && req.body.code) || "";
  const code = String(rawCode).trim().toUpperCase();

  if (!COUPONS[code]) {
    return res.status(400).json({ error: "Invalid coupon code" });
  }

  // Allows SAVE1000 to be applied repeatedly without duplicate or floor checks
  cart.coupons.push(code);

  return res.json(getCartSnapshot());
};

exports.checkout = (_req, res) => {
  if (cart.items.length === 0) {
    return res.status(400).json({ error: "Cart is empty" });
  }

  const { subtotal, discountAmount, finalTotal } = calculateTotals();
  if (finalTotal < 0) {
    throw new Error("Cannot charge negative amount");
  }

  const order = {
    orderId: `ORD-${Date.now()}`,
    items: [...cart.items],
    coupons: [...cart.coupons],
    subtotal,
    discountAmount,
    chargedAmount: finalTotal,
  };

  cart = { items: [], coupons: [] };
  return res.json({ message: "Order placed successfully", order });
};

exports.resetCart = (_req, res) => {
  cart = { items: [], coupons: [] };
  res.json(getCartSnapshot());
};
