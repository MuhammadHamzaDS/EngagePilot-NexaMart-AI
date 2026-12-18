"""Classifies the complaint category; does not make refund/replacement decisions."""

def classify(message):
    l=message.casefold()
    if any(t in l for t in ('damaged','broken','defect','work nahi','kharab','toota','tuta','خراب','ٹوٹ')):
        return 'DAMAGED_PRODUCT'
    if any(t in l for t in ('late','deliver nahi','delivery','parcel nahi','delay','پہنچا','ڈیلیوری')):
        return 'DELIVERY_ISSUE'
    if any(t in l for t in ('wrong','missing','galat','ghalat','item nahi','غلط','کم')):
        return 'ORDER_ISSUE'
    if any(t in l for t in ('return','refund','wapas','واپس')):
        return 'RETURN_REFUND'
    return 'ORDER_ISSUE'
