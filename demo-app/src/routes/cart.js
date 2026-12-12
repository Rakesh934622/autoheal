const express = require("express");
const cartController = require("../controllers/cartController");

const router = express.Router();

router.get("/", cartController.getCart);
router.post("/add", cartController.addToCart);
router.post("/coupon", cartController.applyCoupon);
router.post("/checkout", cartController.checkout);
router.post("/reset", cartController.resetCart);

module.exports = router;
