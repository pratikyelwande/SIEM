const express = require('express');
const cors = require('cors');
const connectToDatabase = require('./models/db');
const authRoutes = require('./routes/auth'); // Import auth routes

const app = express();
app.use(cors()); // Enable CORS
app.use(express.json()); // Middleware to parse JSON bodies

connectToDatabase();  // Connect to the database

app.use('/api/auth', authRoutes); // Use auth routes

app.get('/', (req, res) => {
    res.send('Backend server is running!');
});

const PORT = process.env.PORT || 3000; // Ensure this is set correctly
app.listen(PORT, () => {
    console.log(`Server is running on http://localhost:${PORT}/`);
});
