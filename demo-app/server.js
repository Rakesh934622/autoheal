const path = require("path");
const express = require("express");
const cartRoutes = require("./src/routes/cart");

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());
app.use(express.static(path.join(__dirname, "public")));
app.use("/api/cart", cartRoutes);

app.use((err, req, res, _next) => {
  console.error("[DemoStore Error]", err.message);
  res.status(500).json({ error: err.message || "Internal Server Error" });
});

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`GhostQA Demo Store running at http://localhost:${PORT}`);
  });
}

module.exports = app;
