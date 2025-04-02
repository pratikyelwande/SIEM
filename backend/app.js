const express = require('express');
const connectToDatabase = require('./models/db');

const app = express();

connectToDatabase();

app.get('/', (req, res) => {
  res.send('Backend server is running!');
});

const PORT = process.env.PORT || 3001;
app.listen(PORT, () => {
  console.log(`Server is running on http://localhost:${PORT}/`);
});
