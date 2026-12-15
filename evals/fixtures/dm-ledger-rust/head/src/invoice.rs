use std::collections::HashSet;

use crate::money::Amount;

/// One row of an invoice.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Line {
    pub product: String,
    pub quantity: u32,
    pub price: Amount,
}

/// A request for payment, made of the lines that belong to it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Invoice {
    pub number: String,
    pub currency: String,
    pub lines: Vec<Line>,
}

impl Invoice {
    /// Returns the sum, in the minor units of the invoice's currency, of the
    /// prices of the lines' products times the lines' quantities.
    pub fn total(&self) -> i64 {
        let mut sum_minor = 0;
        for line in &self.lines {
            sum_minor += line.price.times(i64::from(line.quantity)).minor;
        }
        sum_minor
    }
}

/// A category tree is a named category and the category trees under it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CategoryTree {
    pub name: String,
    pub products: HashSet<String>,
    pub children: Vec<CategoryTree>,
}

impl CategoryTree {
    /// Checks whether the product is in this category or in one under it.
    pub fn owns(&self, product: &str) -> bool {
        self.products.contains(product) || self.children.iter().any(|c| c.owns(product))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn line(product: &str, quantity: u32, price: Amount) -> Line {
        Line {
            product: product.to_owned(),
            quantity,
            price,
        }
    }

    fn tree(name: &str, products: &[&str], children: Vec<CategoryTree>) -> CategoryTree {
        CategoryTree {
            name: name.to_owned(),
            products: products.iter().map(|p| p.to_string()).collect(),
            children,
        }
    }

    #[test]
    fn total_sums_price_times_quantity() {
        let inv = Invoice {
            number: "2026-001".to_owned(),
            currency: "EUR".to_owned(),
            lines: vec![
                line("tea", 3, Amount::new(250, "EUR")),
                line("cup", 1, Amount::new(900, "EUR")),
            ],
        };
        assert_eq!(
            Amount::new(inv.total(), &inv.currency),
            Amount::new(1650, "EUR")
        );
    }

    #[test]
    fn tree_owns_nested_products() {
        let tree = tree("drinks", &["water"], vec![tree("hot", &["tea"], vec![])]);
        assert!(tree.owns("tea"));
        assert!(!tree.owns("cup"));
    }
}
