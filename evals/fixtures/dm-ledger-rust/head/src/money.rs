use std::fmt;

/// A sum of money in one currency, counted in that currency's minor units,
/// so that no arithmetic on it ever rounds. An invoice line's price is one, and
/// so is the invoice total that it adds up to.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Amount {
    pub minor: i64,
    pub currency: String,
}

/// Two amounts that cannot be added, because their currencies differ.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CurrencyMismatch {
    pub ours: String,
    pub theirs: String,
}

impl fmt::Display for CurrencyMismatch {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "cannot add {} to {}", self.theirs, self.ours)
    }
}

impl std::error::Error for CurrencyMismatch {}

impl Amount {
    pub fn new(minor: i64, currency: &str) -> Amount {
        Amount {
            minor,
            currency: currency.to_owned(),
        }
    }

    /// Errors with [`CurrencyMismatch`] when the currencies differ.
    pub fn checked_add(&self, other: &Amount) -> Result<Amount, CurrencyMismatch> {
        if other.currency != self.currency {
            return Err(CurrencyMismatch {
                ours: self.currency.clone(),
                theirs: other.currency.clone(),
            });
        }
        Ok(Amount::new(self.minor + other.minor, &self.currency))
    }

    pub fn times(&self, n: i64) -> Amount {
        Amount::new(self.minor * n, &self.currency)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adds_one_currency_only() {
        assert_eq!(
            Amount::new(150, "EUR").checked_add(&Amount::new(50, "EUR")),
            Ok(Amount::new(200, "EUR"))
        );
        assert!(Amount::new(1, "EUR")
            .checked_add(&Amount::new(1, "USD"))
            .is_err());
    }
}
