-- GFK product search query
-- Adjust table/column names when the real schema is available.
SELECT TOP (:limit)
    ProductName AS name,
    Brand AS brand,
    Model AS model,
    EAN AS ean,
    Category AS category,
    Specifications AS specifications
FROM Products
WHERE ProductName LIKE :pattern
   OR Brand LIKE :pattern
   OR Model LIKE :pattern
   OR EAN LIKE :pattern
ORDER BY ProductName
