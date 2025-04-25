const express = require("express");
const session = require("express-session");
const passport = require("passport");
const dotenv = require("dotenv");
const cors = require("cors");
const connectDB = require("./config/db");
const authRoutes = require("./routes/authRoutes");
const passportConfig = require("./config/passport-setup"); // Ensure this is the correct path

dotenv.config();

const app = express();

app.use(express.json());
app.use(cors());

app.use(session({
  secret: 'your-secret-key', // Replace with a secure secret!
  resave: false,
  saveUninitialized: false, // Usually better to use false
}));

app.use(passport.initialize());
app.use(passport.session()); // Now this will work correctly

connectDB();

app.use("/auth", authRoutes);

app.use("/", (req, res) => {
  res.send("<h1>API is running...</h1>");
});

const PORT = process.env.PORT || 5000;
app.listen(PORT, () => console.log(`Server running on port ${PORT}`));
